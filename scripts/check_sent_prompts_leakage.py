#!/usr/bin/env python3
"""Check every response record against the committed leakage test (2026-11-27).

The prompt actually sent is not stored, only its hash: prompt_hash = sha256(TEMPLATE_VERSION + prompt)[:16].
For each record we (1) re-render the case with auditors/prompt.py and require the hash to match (so the
text sent is exactly the text the leakage test checks), and (2) require that case to have passed every
test in tests/test_leakage.py (junit XML given on the command line). Prints counts per file.
Usage: python3 scripts/check_sent_prompts_leakage.py JUNIT_XML RAW1 [RAW2 ...]
"""
import collections
import json
import os
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from auditors.prompt import TEMPLATE_VERSION, prompt_hash, render  # noqa: E402
from auditors.run import refuse_unfrozen  # noqa: E402


def leakage_results(junit):
    per_case = collections.defaultdict(list)
    global_ok = True
    for tc in ET.parse(junit).getroot().iter("testcase"):
        failed = any(ch.tag in ("failure", "error") for ch in tc)
        name = tc.get("name")
        if "[" in name:
            per_case[name[name.index("[") + 1:-1]].append(not failed)
        else:
            global_ok &= not failed
    return {c: all(v) and len(v) == 3 for c, v in per_case.items()}, global_ok


def main():
    junit, files = sys.argv[1], sys.argv[2:]
    passed, global_ok = leakage_results(junit)
    cases = {c["case_id"]: c for c in map(json.loads, open(os.path.join(ROOT, "data", "cases.jsonl")))}
    want = {cid: prompt_hash(render(c)) for cid, c in cases.items() if c["scorable"]}
    out = {"template_version": TEMPLATE_VERSION, "template_test_passed": global_ok, "files": {}}
    for f in files:
        n = collections.Counter()
        bad = []
        refuse_unfrozen(f)
        for r in map(json.loads, open(f)):
            n["records"] += 1
            if r["case_id"] not in want:
                n["case_not_scorable"] += 1; bad.append((r["model"], r["case_id"], "not scorable")); continue
            if r.get("template_version") != TEMPLATE_VERSION or r["prompt_hash"] != want[r["case_id"]]:
                n["hash_mismatch"] += 1; bad.append((r["model"], r["case_id"], "hash mismatch")); continue
            if r["case_id"] not in passed:
                n["case_not_in_leakage_run"] += 1; bad.append((r["model"], r["case_id"], "not tested")); continue
            n["pass" if passed[r["case_id"]] else "leak_test_failed"] += 1
        out["files"][os.path.relpath(f, ROOT)] = {"counts": dict(n), "problems": bad[:50]}
        print(os.path.relpath(f, ROOT), dict(n))
    json.dump(out, open(os.path.join(ROOT, "results", "leakage_check_sent_prompts.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
