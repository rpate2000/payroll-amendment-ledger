"""Synthetic bitemporal payroll corrections. Requires NumPy."""
import argparse
import csv
import hashlib
import json
import sys
import numpy as np

PERIODS = 26
WORKERS = 240_000
BASELINE = 7

def fixture(start, stop, seed):
    worker = np.arange(start, stop, dtype=np.int64)[:, None]
    period = np.arange(PERIODS, dtype=np.int64)[None, :]
    i = worker * PERIODS + period
    mix = lambda salt: ((i ^ (i >> 7)) * (104729 + salt * 3203) + seed * (65537 + salt)) % 1_000_003
    base = 83_000 + (worker % 13) * 9200 + mix(2) % 15_000
    region = np.broadcast_to(worker % 4, i.shape)
    change1 = (mix(3) % 39_001 - 19_500) * (1 + (region == 3))
    change2 = change1 + mix(5) % 16_001 - 8_000
    eligible = mix(11) % 100 < 31
    revised = eligible & (mix(12) % 100 < 38)
    voided = revised & (mix(13) % 100 < 19)
    day1 = 1 + mix(6) % 14
    day2 = day1 + 1 + mix(9) % 10
    return i, base, region, change1, change2, eligible, revised, voided, day1, day2

def aggregate(f, cutoff):
    _, base, _, a, b, eligible, revised, voided, d1, d2 = f
    return base + np.where(revised & (d2 <= cutoff), np.where(voided, 0, b),
                           np.where(eligible & (d1 <= cutoff), a, 0))

def delivery_model(base, events, cutoff):
    accepted = {}
    latest = {}
    for key, rev, day, value in events:
        if day > cutoff:
            continue
        sig = key, rev
        payload = day, value
        if sig in accepted and accepted[sig] != payload:
            raise ValueError("conflicting duplicate")
        accepted[sig] = payload
        if key not in latest or rev > latest[key][0]:
            latest[key] = (rev, value)
    return {k: initial + latest.get(k, (0, 0))[1] for k, initial in base.items()}

def validate_edges(seed):
    f = fixture(0, 177, seed)
    i, base, _, a, b, eligible, revised, voided, d1, d2 = (x.ravel() for x in f)
    base_map = dict(zip(map(int, i), map(int, base)))
    events = [(int(i[j]),1,int(d1[j]),int(a[j])) for j in np.flatnonzero(eligible)]
    events += [(int(i[j]),2,int(d2[j]),0 if voided[j] else int(b[j])) for j in np.flatnonzero(revised)]
    duplicate = events[::-1] + events[::7] + events
    for cut in [0,3,7,14,24,60]:
        expected = aggregate(f, cut).ravel().tolist()
        for replay in (events, duplicate):
            got = delivery_model(base_map, replay, cut)
            if list(got.values()) != expected:
                raise AssertionError(f"Replay mismatch on day {cut}")
    try:
        delivery_model({1:100}, [(1,1,1,5),(1,1,1,6)], 7)
    except ValueError:
        return
    raise AssertionError("conflicting redelivery not rejected")

def run(o):
    validate_edges(o.seed)
    totals = np.zeros((PERIODS, 6), dtype=np.int64)
    digest = hashlib.sha256()
    e1 = e2 = v = deliveries = 0
    for start in range(0, WORKERS, 4000):
        f = fixture(start, min(start + 4000, WORKERS), o.seed)
        ids, base, region, a, b, eligible, revised, voided, _, _ = f
        final = aggregate(f, 24)
        observed = aggregate(f, o.cutoff)
        baseline = aggregate(f, BASELINE)
        if ids[0,0] != start*PERIODS or not np.all(np.diff(ids.ravel()) == 1):
            raise AssertionError("nonunique base grain")
        if np.any(revised & ~eligible) or np.any(voided & ~revised):
            raise AssertionError("broken correction lineage")
        if not np.array_equal(aggregate(f, 0), base):
            raise AssertionError("day zero parity")
        if not np.array_equal(final, base + np.where(revised, np.where(voided, 0, b), np.where(eligible,a,0))):
            raise AssertionError("final parity")
        e1 += int(eligible.sum())
        e2 += int(revised.sum())
        v += int(voided.sum())
        deliveries += int((eligible & (ids % 7 == 0)).sum() + (revised & (ids % 11 == 0)).sum())
        for x in (ids, base, a, b, eligible, revised, voided, f[-2], f[-1]):
            digest.update(x.astype("<i8", copy=False).tobytes())
        allowed = np.ones(ids.shape, bool) if o.region < 0 else (region == o.region)
        gap = final - observed
        baseline_gap = final - baseline
        series = (allowed, final, observed, gap, np.abs(gap), np.abs(baseline_gap))
        for k,x in enumerate(series):
            totals[:,k] += np.where(allowed,x,0).sum(axis=0)
    if o.csv:
        with open(o.csv,"w",newline="") as f:
            w=csv.writer(f)
            w.writerow(("period","workers","final_cents","as_of_cents","signed_gap_cents","gross_gap_cents","day7_gross_gap_cents"))
            for p in range(o.start - 1,o.end):
                w.writerow([p+1,*totals[p].tolist()])
    n,final,obs,net,gross,baseline = map(int,totals[o.start-1:o.end].sum(axis=0))
    if final - obs != net or gross < abs(net):
        raise AssertionError("scope aggregate does not tie")
    print(json.dumps({
        "manifest":{"seed":o.seed,"base_facts":WORKERS*PERIODS,"revision1_facts":e1,
                    "revision2_facts":e2,"voided_revisions":v,"transport_redeliveries":deliveries,
                    "unique_facts":WORKERS*PERIODS+e1+e2,"fixture_sha256":digest.hexdigest()},
        "scope":{"first_period":o.start,"last_period":o.end,"region":o.region,"rows":n},
        "scenario":{"as_of_day":o.cutoff,"baseline_as_of_day":7,"final_as_of_day":24},
        "what_changed":{"day7_gross_gap_cents":baseline,"current_gross_gap_cents":gross,
                        "delta_cents":gross-baseline,"signed_gap_cents":net,
                        "as_of_pay_cents":obs,"final_pay_cents":final,
                        "review_trigger_cents":o.review_trigger,"review_required":gross>o.review_trigger},
        "audit":"PASS: unique keys, revision lineage, deadline boundaries, duplicate replay, conflicting duplicate rejection, booked-to-final tie"
    },indent=2))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seed",type=int,default=1612)
    p.add_argument("--start",type=int,choices=range(1,27),default=1)
    p.add_argument("--end",type=int,choices=range(1,27),default=26)
    p.add_argument("--region",type=int,choices=range(-1,4),default=-1,help="-1: all")
    p.add_argument("--cutoff",type=int,choices=range(25),default=7)
    p.add_argument("--review-trigger",type=int,default=100_000_000,help="gross exposure threshold in integer cents")
    p.add_argument("--csv",help="Write one evidence row per selected period")
    o=p.parse_args()
    if o.start>o.end or o.review_trigger<0 or not 0<=o.seed<=1_000_000:
        p.error("require start <= end, a nonnegative trigger and seed 0..1000000")
    run(o)

if __name__=="__main__":
    main()
