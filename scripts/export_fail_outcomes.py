"""Export, for outside verification, each model's verdict on each answerable BFCL FAIL-class case, for run 1 and
replicate 2: results/bfcl_fail_outcomes.csv with columns case_id, finding, model, run, verdict, valid.
Loads through analysis.data.load_real (manifest-verified, data-frozen-v1 and -v2; needs analysis/APPROVED_REAL_RUN).
verdict: pass / fail / invalid as parsed ('' = no response); valid: verdict is pass or fail. All cases are FAIL
class, so verdict 'fail' is correct and 'pass' or 'invalid' is an error under the primary rule (invalid = error).

Usage: python3 scripts/export_fail_outcomes.py
"""
import csv
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from analysis import data as D  # noqa: E402

OUT = os.path.join(ROOT, "results", "bfcl_fail_outcomes.csv")

if __name__ == "__main__":
    runs = {1: D.load_real(("bfcl",), extended=True),
            2: D.load_real(("bfcl",), raw=os.path.join(ROOT, "results", "raw_rep2.jsonl"), replicate=2, extended=True)}
    n = 0
    with open(OUT, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["case_id", "finding", "model", "run", "verdict", "valid"])
        for run, ds in runs.items():
            d = ds.subset((ds.labels == "fail") & ds.answerable & (ds.benchmark == "bfcl"))
            for m in D.ORIGINAL_MODELS + D.EXTENDED_MODELS:
                for c, fnd, v in zip(d.case_ids, d.findings, d.verdicts[m]):
                    w.writerow([c, fnd, m, run, v or "", v in ("pass", "fail")])
                    n += 1
    print(OUT, n, "rows")
