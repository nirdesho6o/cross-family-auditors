"""Write results/raw_manifest.json: sha256 of every results/raw*.jsonl. Run once, after the last model call,
and commit it; analysis/data.py refuses real data whose raw files don't match it.
With --deepswe / --rerouted (PREREG s11 2026-12-24, data-frozen-v3): the same for results/deepswe/ and results/rerouted/
(bytes are hashed and lines counted; nothing is parsed).
With --extended: results/extended/raw_manifest.json for the models added by PREREG s11 2026-12-15 (data-frozen-v2).

Usage: python3 scripts/write_raw_manifest.py [--extended | --deepswe | --rerouted]
"""
import datetime as dt
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from analysis.data import DEEPSWE_RESULTS, REROUTED_RESULTS, EXT_MANIFEST, EXT_RESULTS, RAW_MANIFEST, RESULTS, raw_hashes  # noqa: E402


def write(results_dir, manifest):
    if os.path.exists(manifest):
        sys.exit(f"{manifest} exists; it is written once. Remove it deliberately if the raw files must change.")
    h = raw_hashes(results_dir)
    json.dump({"written_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
               "records": {k: sum(1 for l in open(os.path.join(results_dir, k)) if l.strip()) for k in h},
               "sha256": h}, open(manifest, "w"), indent=1)
    print(json.dumps(h, indent=1))


if __name__ == "__main__":
    if sys.argv[1:] == ["--extended"]:
        write(EXT_RESULTS, EXT_MANIFEST)
    elif sys.argv[1:] in (["--deepswe"], ["--rerouted"]):
        d = DEEPSWE_RESULTS if sys.argv[1] == "--deepswe" else REROUTED_RESULTS
        write(d, os.path.join(d, "raw_manifest.json"))
    elif not sys.argv[1:]:
        write(RESULTS, RAW_MANIFEST)
    else:
        sys.exit(__doc__)
