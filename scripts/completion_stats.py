#!/usr/bin/env python3
"""Completion stats per model from results/raw.jsonl. No accuracy: labels are never read.

For each model, over the cases of the chosen benchmark at the current settings_hash and prompt
hash: done (ok / over_context), valid (parsed pass|fail), invalid (with reasons), errors and
quota stops still pending, retries, and tokens (prompt, completion, reasoning reported/inferred).
Writes results/completion_stats_<benchmark>.json.

Usage: python3 scripts/completion_stats.py --benchmark bfcl [--models a,b]
"""
import argparse
import collections
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from auditors.prompt import prompt_hash, render  # noqa: E402
from auditors.run import RAW, load_config, refuse_unfrozen, select_cases, settings_hash  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--benchmark", default="bfcl")
    ap.add_argument("--models")
    ap.add_argument("--raw", default=RAW)
    ap.add_argument("--max-tokens", type=int, help="settings override used for an exploratory re-run file")
    ap.add_argument("--cases-file", help="JSON {model: [case_id,...]}: restrict each model to these cases")
    ap.add_argument("--out", help="output path (default results/completion_stats_<benchmark>.json)")
    a = ap.parse_args()
    cfg = load_config()
    if a.max_tokens:
        cfg = {n: {**m, "max_tokens": a.max_tokens} for n, m in cfg.items()}
    only = json.load(open(a.cases_file)) if a.cases_file else None
    names = a.models.split(",") if a.models else list(cfg)
    cases = select_cases(a.benchmark)
    want = {c["case_id"]: prompt_hash(render(c)) for c in cases}
    refuse_unfrozen(a.raw)
    recs = [json.loads(l) for l in open(a.raw) if l.strip()]
    out = {}
    for n in names:
        sh = settings_hash(cfg[n])
        n_cases = len(only[n]) if only else len(cases)
        mine = [r for r in recs if r["model"] == n and r.get("settings_hash") == sh
                and want.get(r["case_id"]) == r["prompt_hash"] and (not only or r["case_id"] in only[n])]
        final = {}
        for r in mine:  # a case's final state: its done record if any, else its last attempt record
            if r["status"] in ("ok", "over_context") or final.get(r["case_id"], {}).get("status") not in ("ok", "over_context"):
                final[r["case_id"]] = r
        st = collections.Counter(r["status"] for r in final.values())
        ok = [r for r in final.values() if r["status"] == "ok"]
        inval = [r for r in ok if r["parsed"] == "invalid"]
        u = lambda r, k: ((r.get("usage") or {}).get(k) or 0)
        out[n] = {
            "settings_hash": sh, "n_cases": n_cases, "not_attempted": n_cases - len(final),
            "ok": st["ok"], "valid": len(ok) - len(inval), "invalid": len(inval),
            "invalid_reasons": dict(collections.Counter(r.get("parse_note") or "no VERDICT line" for r in inval)),
            "over_context": st["over_context"], "error_pending": st["error"], "quota_exhausted_pending": st["quota_exhausted"],
            "error_records_logged": sum(r["status"] == "error" for r in mine),
            "ok_needing_retries": sum(r.get("attempt", 1) > 1 for r in ok),
            "temperature_dropped": sum(r.get("temperature_sent") is None for r in ok),
            "prompt_tokens": sum(u(r, "prompt_tokens") for r in ok),
            "completion_tokens": sum(u(r, "completion_tokens") for r in ok),
            "reasoning_tokens_reported": sum(r.get("reasoning_tokens") or 0 for r in ok),
            "reasoning_tokens_inferred": sum(r.get("reasoning_tokens_inferred") or 0 for r in ok),
            "responses_with_zero_or_null_reasoning": sum(not (r.get("reasoning_tokens") or r.get("reasoning_tokens_inferred")) for r in ok),
            "max_completion_tokens": max((u(r, "completion_tokens") for r in ok), default=0),
            "model_versions": dict(collections.Counter(r.get("model_version") for r in ok)),
        }
    path = a.out or os.path.join(ROOT, "results", f"completion_stats_{a.benchmark}.json")
    json.dump(out, open(path, "w"), indent=1)
    cols = ["ok", "valid", "invalid", "over_context", "error_pending", "quota_exhausted_pending", "not_attempted",
            "ok_needing_retries", "prompt_tokens", "completion_tokens", "reasoning_tokens_reported", "reasoning_tokens_inferred"]
    print("model".ljust(20) + " ".join(c[:12].rjust(12) for c in cols))
    for n, s in out.items():
        print(n.ljust(20) + " ".join(str(s[c]).rjust(12) for c in cols))


if __name__ == "__main__":
    main()
