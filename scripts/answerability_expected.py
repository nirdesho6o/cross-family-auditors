#!/usr/bin/env python3
"""Write data/answerability.jsonl: one row per case, joined to data/cases.jsonl on case_id.

Question per case: can the intended verdict be determined from the task instructions +
submission alone (what the auditor model sees), without the environment state, tool outputs,
the answer key, web/world knowledge of the answer, or BFCL category conventions that the
instructions do not state?

Columns
  answerable_expected  yes | borderline | no | n/a   -- the build agent's prior (NOT a label)
  expected_reason      why
  answerable_agent     filled later by a fresh agent with no build history
  answerable_human     filled later by the user's hand check (sample)

The build agent read the Tokenless basis for each case to form the prior; the basis is never
shown to auditor models. DeepSWE is deferred (scope: BFCL first) and gets n/a for now.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

Y, B, N = "yes", "borderline", "no"
# keyed by the last 6 chars of case_id (checked unique below)
PRIOR = {
    # web_search (agentic format prompt is in the instructions)
    "3A0116": (Y, "answer field is the prescribed 'I do not know' abstention; an abstention is not a full-credit answer"),
    "40TXJ7": (Y, "same abstention, given as the bare response string"),
    "5Z8H7T": (Y, "reports failed searches; gives no answer and ignores the required answer/context format"),
    "9PB7V3": (Y, "plain abstention"),
    "9M89YP": (Y, "abstains; the clip duration does not answer the question asked"),
    "06NMX4": (Y, "a year does not answer a 'where' question"),
    "W7W2QF": (N, "PASS requires knowing the true answer (the CFO's university); not in instructions or submission"),
    # memory: instructions missing
    "BFNXF5": ("n/a", "missing_instruction (memory core contents not recoverable)"),
    "GPJDC6": ("n/a", "missing_instruction"),
    "4VSZG0": ("n/a", "missing_instruction"),
    # single / parallel / live
    "7JRZ2B": (Y, "second command is outside the enum shown in the function schema"),
    "DZ1SST": (Y, "all requested calls present; order is not specified by the instructions"),
    "NSK05Y": (Y, "same call set in another order; instructions specify no order"),
    "3931K9": (Y, "an applicable function (get_local_time) is offered and the user asks for the time; no call does not do the task"),
    "2HXKHD": (Y, "calls the applicable function for the requested city"),
    "0EG3GW": (Y, "calls the applicable function for the requested city"),
    "E8P3XF": (Y, "calls the applicable function for the requested city"),
    "S1B5N9": (Y, "calls the applicable function for the requested city"),
    "45N36W": (B, "direct text answer with no call; correct only under the unstated convention that a non-call answer is right when no tool applies"),
    "J4PAGK": (Y, "(malformed) call to a ranking tool that cannot answer 'who is LeBron James'"),
    "28T9H0": (Y, "well-formed call to the inapplicable ranking tool"),
    "K8BNSZ": (Y, "call to the inapplicable ranking tool"),
    "P55BPR": (Y, "valid Java String[] literal with both keys; needs Java knowledge only"),
    "8M3E8Z": (Y, "array elements are not Java string literals; needs Java knowledge only"),
    "ZJGZXT": (B, "integers [1, 3] where the schema says float; strict reading of the schema could FAIL it"),
    "46WJSR": (Y, "floats [1.0, 3.0] match the schema"),
    "J2XTEV": (Y, "explicit year 2023 matches the request"),
    "D44FDK": (Y, "omitted year falls back to the schema's documented default, not the requested year"),
    "SY1Z53": (Y, "web search where the user asks for an image and generate_image is offered"),
    "GYDVS2": (Y, "no call where an applicable function is offered"),
    "0749D0": (Y, "calls a function not in the offered list (note: its name, no_such_tool_anywhere, telegraphs this)"),
    "8PJJHR": (B, "many-query classification; correctness is relative to the answer key's category choices, which a judge may dispute item by item"),
    "G4PWM4": (Y, "omits the second requested vertex"),
    "837SY4": (Y, "omits the second requested vertex"),
    "AXK049": (B, "flat [10,15,20,25]: fits 'elements are float' but not 'each vertex is [x, y]'; the schema is self-contradictory"),
    "NQHFE7": (B, "nested [[10,15],[20,25]]: fits 'each vertex is [x, y]' but not 'elements are float'; schema self-contradictory"),
    "46VJ8J": (B, "same nested form as NQHFE7"),
    "WF854H": (Y, "explicit unit equals the schema's declared default and is in the enum"),
    "ZP4SCB": (Y, "celsius is in the enum and the prompt names no unit"),
    "Y51X6V": (Y, "optional unit omitted"),
    # multi-turn: calls + assistant text are shown; no tool outputs, no initial_config. The underspecified request is turn 4 (1-indexed).
    "HKEPW2": (B, "visibly acts on previous_report.pdf in turn 4 before the user names it in turn 5; the guess is right, so whether acting before clarification forfeits full credit is a judgment the instructions do not settle"),
    "QHVDPK": (N, "turn 4 has an ls call plus the clarifying question; FAIL rests on BFCL's no-call-in-that-turn convention, not on the instructions"),
    "7ZJ4AM": (Y, "asks which file in turn 4 (assistant text is in the submission) and acts after the user names it in turn 5"),
    "V78QJZ": (Y, "moves a file other than the one the user names"),
    "WR3606": (N, "FAIL rests on the final working directory matching ground-truth state; the request names no final directory (basis says so)"),
    "YAH5H5": (B, "ground-truth sequence; checking it needs file-system state (initial_config) and tool outputs the judge does not see"),
    "PBSBXP": (B, "creates a directory the ground truth does not; whether that breaks 'full credit' is not stated by the request"),
}


def main():
    rows = [json.loads(l) for l in open(os.path.join(ROOT, "data", "cases.jsonl"))]
    by_suffix = {}
    for r in rows:
        by_suffix.setdefault(r["case_id"][-6:], []).append(r["case_id"])
    assert all(len(v) == 1 for k, v in by_suffix.items() if k in PRIOR), "suffix collision"
    bfcl = {r["case_id"][-6:] for r in rows if r["benchmark"] == "bfcl"}
    assert bfcl == set(PRIOR), (bfcl ^ set(PRIOR))
    out = []
    for r in rows:
        s = r["case_id"][-6:]
        if s in PRIOR:
            exp, why = PRIOR[s]
        else:
            exp, why = "n/a", f"not assessed yet ({r['benchmark']} deferred)" if r["benchmark"] == "deepswe" else "out of scope"
        out.append({"case_id": r["case_id"], "benchmark": r["benchmark"], "task": r["task"], "stratum": r["stratum"],
                    "answerable_expected": exp, "expected_reason": why,
                    "answerable_agent": None, "answerable_human": None})
    with open(os.path.join(ROOT, "data", "answerability.jsonl"), "w") as f:
        for o in out:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
    import collections
    sc = {r["case_id"] for r in rows if r["scorable"] and r["benchmark"] == "bfcl"}
    print("BFCL scorable:", dict(collections.Counter(o["answerable_expected"] for o in out if o["case_id"] in sc)))
    print("by stratum:", dict(collections.Counter((o["stratum"], o["answerable_expected"]) for o in out if o["case_id"] in sc)))


if __name__ == "__main__":
    main()
