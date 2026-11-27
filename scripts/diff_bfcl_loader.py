#!/usr/bin/env python3
"""Compare our re-implemented BFCL instruction rendering (data/cases.jsonl) with
bfcl_eval's own load_dataset_entry at the pinned commit.

Run with the pinned venv:  cache/venv-bfcl/bin/python scripts/diff_bfcl_loader.py
Writes results/bfcl_loader_diff.json and prints a summary.
"""
import difflib
import json
import os
import sys

from bfcl_eval.utils import extract_test_category_from_id, load_dataset_entry

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rows = [json.loads(l) for l in open(os.path.join(ROOT, "data", "cases.jsonl"))]
ours = {}
for r in rows:
    if r["benchmark"] == "bfcl" and r["task_instructions"] is not None:
        ours.setdefault(r["task"], r["task_instructions"])
tasks = sorted({r["task"] for r in rows if r["benchmark"] == "bfcl"})

cache, report = {}, []
for t in tasks:
    cat = extract_test_category_from_id(t)
    if cat not in cache:
        cache[cat] = {e["id"]: e for e in load_dataset_entry(cat, include_prereq=False)}
    e = cache[cat].get(t)
    if e is None:
        report.append({"task": t, "status": "not_found_by_official_loader"}); continue
    official = json.dumps({"question": e["question"], "function": e["function"]}, indent=2, ensure_ascii=False)
    mine = ours.get(t)
    if mine is None:
        report.append({"task": t, "status": "ours_missing_instruction",
                       "official_extra_keys": sorted(set(e) - {"id", "question", "function"})}); continue
    diff = list(difflib.unified_diff(official.splitlines(), mine.splitlines(), "official", "ours", lineterm="", n=1))
    report.append({"task": t, "status": "identical" if not diff else "DIFFERENT", "diff": diff[:60],
                   "official_extra_keys": sorted(set(e) - {"id", "question", "function"})})

os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
json.dump(report, open(os.path.join(ROOT, "results", "bfcl_loader_diff.json"), "w"), indent=1)
for r in report:
    print(f"{r['task']:30} {r['status']:28} extra keys in official entry (not rendered): {r.get('official_extra_keys')}")
    for line in r.get("diff", [])[:20]:
        print("    " + line)
print(f"\n{sum(r['status']=='identical' for r in report)}/{len(report)} identical")
