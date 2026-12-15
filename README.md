# Payroll Amendment Ledger

**Decision:** Is the gross exposure from retroactive payroll corrections above a review trigger, even if the signed variance looks small? Reconstruct what a reviewer actually knew at a selected cutoff, then compare with the complete synthetic ledger. This is a data-pipeline and UAT exercise, not a payroll calculator or a claim of production payroll experience.

## Result preview

[Open the standalone interactive demo](https://rydham-analytics-previews-0100.vercel.app/payroll-amendment-ledger/)

![Gross unresolved payroll exposure falls from 22.04 million units on day 7 to 2.13 million on day 15.](./preview.svg)

The same 720,000 synthetic bookings are compared at every checkpoint. Day 15 is the first shown below the 4 million-unit review trigger.

| Evidence | Observed result |
|---|---:|
| Unique authored facts, seed 1612 | 8,909,520 |
| Base worker-cycle bookings | 6,240,000 |
| First amendments / replacement revisions | 1,934,417 / 735,103 |
| Voids included in replacement revisions | 183,489 |
| Synthetic redeliveries excluded from unique count | 343,386 |
| Day-7 total gross unresolved amount, all regions | 12,326,286,436 cents |
| Day-7 signed final-minus-booked amount | −203,850,680 cents |

On the same scope (region 3, cycles 8–19), waiting to day 15 reduces gross remaining exposure from 2,204,120,567 to 213,086,529 cents. That drops below the sample 400,000,000-cent review trigger. These deliberately large synthetic amounts illustrate the difference between unsigned operational exposure and net impact; they are not calibrated to a real workforce.

## Run

Requires Python 3 and NumPy. No network connection or hosted service is used by the program.

```sh
python -m pip install numpy
python replay.py --csv baseline.csv
python replay.py --region 3 --start 8 --end 19 --cutoff 15 --review-trigger 400000000 --csv stress.csv
python -m unittest -v test_replay
```

The manifest and results are printed as JSON. Use the period CSV to tie the signed and gross figures back to the corresponding per-period scope. `--seed` controls the fixture; cutoff day and review threshold are scenario parameters, while region and cycle range are scope changes. The comparison is always computed at day 7 **on the selected scope**, and day 24 is the synthetic final state. Omit parameters to reset to baseline.

## Data and checks

The primary grain is worker × effective pay cycle. An authored amendment is a new numbered revision attached to that key and available only on its own arrival day. Replacement amounts are complete values relative to the original booking, not incremental versions; a void explicitly returns the key to its original amount. In the independent keyed replay, exact redelivery and reordered deliveries do not change the result, and contradictory payloads at the same key and revision fail closed.

The production-shaped batch computation keeps only a slice of worker keys in memory, checks contiguous identities and valid revision ancestry across every slice, and reconciles the final amount independently. The reference replay checks a 4,602-key fixture at six cutoffs, with duplicated and reordered inputs. The CLI checks tie per-period export to scoped display totals, assert the full fixture manifest, and exercise the baseline and combined scenario. The generated delivery count is separate; the reported 8.9M facts are not padded by retry traffic.

| Skill | Evidence |
|---|---|
| Event modeling and revision controls | `fixture`, `delivery_model` and `validate_edges` in [replay.py](replay.py) |
| Chunked processing and evidence export | `run` in [replay.py](replay.py) |
| Acceptance tests, golden manifest and CSV tie-out | [test_replay.py](test_replay.py) |

No tax rules, legal obligations, actual employer details, individual identity, pay release or banking transactions are represented. The reference is a synthetic step-function model, not a production data contract or proof of regulatory compliance.
