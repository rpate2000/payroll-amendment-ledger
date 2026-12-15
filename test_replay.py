"""Acceptance checks against actual CLI and its exported period ledger."""
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parent
class ReplayAcceptance(unittest.TestCase):
    def example(self, args):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"period.csv"
            p=subprocess.run([sys.executable,str(ROOT/"replay.py"),*args,"--csv",str(path)],check=True,capture_output=True,text=True)
            x=json.loads(p.stdout)
            with path.open() as f:
                rows=list(csv.DictReader(f))
        for col,key in [("final_cents","final_pay_cents"),("as_of_cents","as_of_pay_cents"),("signed_gap_cents","signed_gap_cents"),("gross_gap_cents","current_gross_gap_cents"),("day7_gross_gap_cents","day7_gross_gap_cents")]:
            self.assertEqual(sum(int(r[col]) for r in rows),x["what_changed"][key])
        return x,rows
    def test_baseline(self):
        x,rows=self.example([])
        self.assertEqual(len(rows),26)
        self.assertEqual(x["manifest"]["unique_facts"],8_909_520)
        self.assertEqual(x["manifest"]["fixture_sha256"],"26195f4d4e21f5f670b6ab721d743bac099fd3aeae484f68afe17ef42bd76412")
        self.assertEqual(x["what_changed"]["current_gross_gap_cents"],12_326_286_436)
        self.assertEqual(x["what_changed"]["signed_gap_cents"],-203_850_680)
    def test_combined(self):
        x,rows=self.example(["--region","3","--start","8","--end","19","--cutoff","15","--review-trigger","400000000"])
        self.assertEqual([int(r["period"]) for r in rows],list(range(8,20)))
        self.assertEqual(x["scope"]["rows"],720_000)
        self.assertEqual(x["what_changed"]["current_gross_gap_cents"],213_086_529)
        self.assertFalse(x["what_changed"]["review_required"])
if __name__=="__main__":
    unittest.main()
