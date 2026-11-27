#!/usr/bin/env python3
"""Scan every BFCL input file's JSON keys (recursively, incl. JSON / Python-literal dicts
encoded inside strings) and flag answer-like keys. Writes results/bfcl_input_keys.json."""
import ast, collections, json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANSWERLIKE = re.compile(r"answer|expected|ground|truth|gold|label|verdict|reward|score|correct|reference|solution|target|pass|fail", re.I)

def decode(s):
    for f in (json.loads, ast.literal_eval):
        try:
            v = f(s)
            if isinstance(v, (dict, list)): return v
        except Exception: pass
    return None

def walk(o, path, out):
    if isinstance(o, dict):
        for k, v in o.items():
            out.append(f"{path}.{k}"); walk(v, f"{path}.{k}", out)
    elif isinstance(o, list):
        for v in o: walk(v, f"{path}[]", out)
    elif isinstance(o, str):
        v = decode(o)
        if v is not None: walk(v, f"{path}<str>", out)

rows = [json.loads(l) for l in open(os.path.join(ROOT, "data/cases.jsonl"))]
per_key = collections.defaultdict(set)
for r in rows:
    if r["benchmark"] != "bfcl": continue
    keys = []; walk(json.load(open(os.path.join(ROOT, r["input_path"]))), "$", keys)
    for k in set(keys): per_key[k].add(r["case_id"])
report = [{"key_path": k, "n_cases": len(v), "answer_like": bool(ANSWERLIKE.search(k.rsplit(".", 1)[-1])),
           "cases": sorted(v)} for k, v in sorted(per_key.items())]
os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
json.dump(report, open(os.path.join(ROOT, "results/bfcl_input_keys.json"), "w"), indent=1)
print(f"{len(report)} distinct key paths across {sum(r['benchmark']=='bfcl' for r in rows)} BFCL inputs")
for e in report:
    print(("ANSWER-LIKE " if e["answer_like"] else "            ") + f"{e['n_cases']:3}  {e['key_path']}")
