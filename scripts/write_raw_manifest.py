"""Write results/raw_manifest.json: sha256 of every results/raw*.jsonl. Run once, after the last model call,
and commit it; analysis/data.py refuses real data whose raw files don't match it.

Usage: python3 scripts/write_raw_manifest.py
"""
import datetime as dt
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from analysis.data import RAW_MANIFEST, raw_hashes  # noqa: E402

if __name__ == "__main__":
    if os.path.exists(RAW_MANIFEST):
        sys.exit(f"{RAW_MANIFEST} exists; it is written once. Remove it deliberately if the raw files must change.")
    h = raw_hashes()
    json.dump({"written_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
               "records": {k: sum(1 for l in open(os.path.join(ROOT, "results", k)) if l.strip()) for k in h},
               "sha256": h}, open(RAW_MANIFEST, "w"), indent=1)
    print(json.dumps(h, indent=1))
