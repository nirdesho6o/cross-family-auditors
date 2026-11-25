#!/usr/bin/env python3
"""Freeze BFCL answerability: data/answerability_final.jsonl (2026-11-24).

builder_label = data/answerability.jsonl answerable_expected (builder's prior)
agent_label   = data/answerability_agent.jsonl label (fresh agent)
adjudicated_label = a third model labeller's label for the 21-case check sample
                    (review/answerability_check.md) plus AXK049; source "model_adjudicator"
author_review = the author reviewed 5 flagged cases and agreed with all (others: null)
final_label   = adjudicated_label if present, else agent_label
Attribution corrected 2026-11-25 to match PREREG.md section 11 (labels unchanged).
"""
import collections
import hashlib
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
METHOD = ("two independent model labellers (builder prior, fresh agent); a third model labeller adjudicated "
          "the 21-case check sample (22 incl. AXK049); the author reviewed the 5 flagged cases and agreed with all.")
AUTHOR_REVIEWED = ["PBSBXP", "NQHFE7", "46VJ8J", "4HZP4SCB", "9PB7V3"]  # reviewed by the author; agreed with all
ADJ = {  # third model labeller's adjudication, 2026-11-24 (case_id suffixes)
    "yes": ["YAH5H5", "45N36W", "8PJJHR", "4HZP4SCB",
            # the 10 random-sample cases (rows 12-21 of review/answerability_check.md)
            "8M3E8Z", "89M89YP", "TJ4PAGK", "8E8P3XF", "2HXKHD", "0749D0", "28T9H0", "P837SY4", "9PB7V3", "TY51X6V"],
    "borderline": ["PBSBXP", "NQHFE7", "46VJ8J", "SEP55BPR", "AXK049"],
    "no": ["QHVDPK", "WR3606", "W7W2QF"],
}


def kappa(a, b):
    labs = sorted(set(a) | set(b)); n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = collections.Counter(a), collections.Counter(b)
    pe = sum(ca[l] * cb[l] for l in labs) / n / n
    return po, pe, (po - pe) / (1 - pe) if pe < 1 else float("nan")


def main():
    cases = [json.loads(l) for l in open(os.path.join(ROOT, "data", "cases.jsonl"))]
    bfcl = [c["case_id"] for c in cases if c["benchmark"] == "bfcl" and c["scorable"]]
    builder = {r["case_id"]: r["answerable_expected"] for r in map(json.loads, open(os.path.join(ROOT, "data", "answerability.jsonl")))}
    agent = {r["case_id"]: r["label"] for r in map(json.loads, open(os.path.join(ROOT, "data", "answerability_agent.jsonl")))}
    assert set(agent) == set(bfcl), "agent labels must cover exactly the scorable BFCL cases"
    adj = {}
    for lab, sfx in ADJ.items():
        for s in sfx:
            m = [c for c in bfcl if c.endswith(s)]
            assert len(m) == 1, (s, m)
            assert m[0] not in adj, s
            adj[m[0]] = lab
    # 21 check-sample cases + AXK049 (not in the sample; adjudicated with its finding-mates)
    assert len(adj) == 22, len(adj)
    reviewed = {}
    for s in AUTHOR_REVIEWED:
        m = [c for c in bfcl if c.endswith(s)]
        assert len(m) == 1 and m[0] in adj, s
        reviewed[m[0]] = True
    rows = []
    for c in bfcl:
        rows.append({"case_id": c, "builder_label": builder[c], "agent_label": agent[c],
                     "adjudicated_label": adj.get(c), "final_label": adj.get(c, agent[c]),
                     "final_source": "model_adjudicator" if c in adj else "agent",
                     "author_review": ({"reviewed": True, "agreed_with_final_label": True} if c in reviewed else None)})
    out = os.path.join(ROOT, "data", "answerability_final.jsonl")
    with open(out, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    meta = {"benchmark": "bfcl", "n": len(rows), "method": METHOD, "frozen": "2026-11-24",
            "attribution_corrected": "2026-11-25 (labels unchanged; see PREREG.md section 11)",
            "n_model_adjudicated": len(adj), "author_reviewed_cases": sorted(reviewed),
            "author_review_outcome": "agreed with all 5",
            "sha256": hashlib.sha256(open(out, "rb").read()).hexdigest(),
            "final_counts": dict(collections.Counter(r["final_label"] for r in rows))}
    b = [r["builder_label"] for r in rows]; a = [r["agent_label"] for r in rows]
    po, pe, k = kappa(b, a)
    meta["builder_agent_agreement"] = {"agree": sum(x == y for x, y in zip(b, a)), "n": len(rows),
                                       "observed": round(po, 4), "expected": round(pe, 4), "cohen_kappa": round(k, 4),
                                       "confusion_builder_x_agent": {f"{x}|{y}": n for (x, y), n in sorted(collections.Counter(zip(b, a)).items())}}
    json.dump(meta, open(os.path.join(ROOT, "data", "answerability_final.meta.json"), "w"), indent=1)
    print(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main()
