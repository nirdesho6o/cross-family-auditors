#!/usr/bin/env python3
"""Count byte-identical, non-empty replicate pairs per model in results/deepswe/ (PREREG s11 2026-12-26: the one count-only
exception to DeepSWE blindness). Response texts are hashed in memory. Output, per model: pairs, identical non-empty pairs.
Nothing else is printed and no file is written; a failure prints only its exception type.

Usage: python3 scripts/count_identical_pairs.py
"""
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from auditors import run as R  # noqa: E402


def digests(path, hashes):
    """{model: {(case_id, prompt_hash): sha256, or None if the response is empty}} of ok records at the route settings."""
    out = {m: {} for m in hashes}
    with open(path) as f:
        for r in map(json.loads, f):
            if r["status"] == "ok" and hashes.get(r["model"]) == r["settings_hash"]:
                t = r["response"] or ""
                out[r["model"]][r["case_id"], r["prompt_hash"]] = hashlib.sha256(t.encode()).hexdigest() if t.strip() else None
    return out


def count(d, hashes):
    """{model: (pairs, identical non-empty pairs)}"""
    a, b = (digests(os.path.join(d, f), hashes) for f in ("raw.jsonl", "raw_rep2.jsonl"))
    return {m: (len(a[m].keys() & b[m].keys()),
                sum(a[m][k] is not None and a[m][k] == b[m][k] for k in a[m].keys() & b[m].keys())) for m in hashes}


def main():
    try:
        cfg = R.load_config(routes=R.ROUTES)
        rows = count(R.DEEPSWE_DIR, {m: R.settings_hash(c) for m, c in cfg.items()})
    except Exception as e:
        raise SystemExit(f"failed: {type(e).__name__}") from None
    print("model pairs identical_nonempty")
    for m, (n, k) in rows.items():
        print(m, n, k)


if __name__ == "__main__":
    main()
