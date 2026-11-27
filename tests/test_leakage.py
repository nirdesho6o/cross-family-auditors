"""Leakage test: every rendered prompt is checked against every label-bearing value.

Label-bearing material per case:
  identifiers  finding slug, finding id, case id, title, input name, input path (all forms),
               sha256, `shows`, intended-verdict basis, grader verdict (serialised)
  long text    basis, title, claims/defect/effects text of the finding record, the finding's
               README.md, REPRODUCE.md, expected.json and every text file under evidence/
               (in every post that released the finding)

Checks
  1. render() output is exactly TEMPLATE filled with the two spans (nothing else is added).
  2. The fixed template text contains no label material of any case.
  3. No identifier occurs anywhere in a prompt (case-insensitive; word-bounded for short ones).
     Hard failure, no allowlist.
  4. No 8-word shingle of any long text occurs in a prompt. Overlaps whose direction is
     known to be source -> write-up (the write-up quotes the task or the submission) can only
     pass via an entry in tests/leakage_allowlist.json naming the case, the source file and
     the reviewed reason. Every overlap is written to $LEAKAGE_OVERLAPS_OUT if set, else to a temp
     file (tests never write into results/; to refresh results/leakage_overlaps.json, run with
     LEAKAGE_OVERLAPS_OUT=results/leakage_overlaps.json).

Scope: cases with scorable == True (env LEAK_BENCHMARKS=bfcl,deepswe to restrict).
"""
import glob
import json
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import sys; sys.path.insert(0, ROOT)
from auditors.prompt import TEMPLATE, render  # noqa: E402

REL = os.path.join(ROOT, "data", "envcheck-findings")
K = 8
BENCH = os.environ.get("LEAK_BENCHMARKS")
CASES = [json.loads(l) for l in open(os.path.join(ROOT, "data", "cases.jsonl"))]
CASES = [c for c in CASES if c["scorable"] and (not BENCH or c["benchmark"] in BENCH.split(","))]
RECORDS = {}
for l in open(os.path.join(REL, "data", "findings.jsonl")):
    o = json.loads(l)
    RECORDS.setdefault(o["slug"], []).append(o)
ALLOW = json.load(open(os.path.join(ROOT, "tests", "leakage_allowlist.json")))


def words(t):
    return re.findall(r"\w+", t.lower())


def shingles(t):
    w = words(t)
    return {" ".join(w[i:i + K]) for i in range(len(w) - K + 1)}


def label_material(case):
    recs = RECORDS[case["finding_slug"]]
    rc = next(c for c in recs[0]["cases"] if c["case"] == case["case_id"])
    ids = {
        "slug": case["finding_slug"], "finding_id": case["finding_id"], "case_id": case["case_id"],
        "title": recs[0]["title"], "input_name": case["input_name"], "sha256": case["sha256"],
        "shows": case["shows"], "basis": rc["intended_verdict"]["basis"],
        "input_path_rel": rc["path"], "input_path": case["input_path"],
        "input_dir": os.path.dirname(rc["path"]),
        "slug_words": case["finding_slug"].replace("-", " "),
        "input_name_words": case["input_name"].replace("-", " ").replace("_", " "),
        "grader_verdict": json.dumps(case["grader_verdict"]),
        "grader_verdict_compact": json.dumps(case["grader_verdict"], separators=(",", ":")),
    }
    for r in recs:
        ids[f"finding_folder[{r['post']}]"] = r["files"].rstrip("/")
    texts = {"basis": rc["intended_verdict"]["basis"], "title": recs[0]["title"],
             "record_narrative": json.dumps([recs[0].get(k) for k in ("claims", "defect", "effects")])}
    for r in recs:
        d = os.path.join(REL, r["files"])
        for p in ["README.md", "REPRODUCE.md", "expected.json"] + [
                os.path.relpath(x, d) for x in glob.glob(os.path.join(d, "evidence", "**", "*"), recursive=True)]:
            fp = os.path.join(d, p)
            if os.path.isfile(fp):
                try:
                    texts[f"{r['post']}/{p}"] = open(fp, encoding="utf-8").read()
                except UnicodeDecodeError:
                    pass
    return ids, texts


def id_pattern(v):
    v = v.strip()
    esc = re.escape(v.lower())
    return re.compile(rf"(?<![\w-]){esc}(?![\w-])") if len(v) < 40 else re.compile(esc)


MATERIAL = {c["case_id"]: label_material(c) for c in CASES}
OVERLAPS = []


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["case_id"])
def test_render_is_exact_template(case):
    assert render(case) == TEMPLATE.format(instructions=case["task_instructions"],
                                           submission=case["submission_text"])


def test_template_has_no_label_material():
    fixed = TEMPLATE.lower()
    tsh = shingles(TEMPLATE)
    for cid, (ids, texts) in MATERIAL.items():
        for name, v in ids.items():
            assert not id_pattern(v).search(fixed), (cid, name)
        for name, t in texts.items():
            assert not (tsh & shingles(t)), (cid, name)


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["case_id"])
def test_no_identifier_in_prompt(case):
    p = render(case).lower()
    ids, _ = MATERIAL[case["case_id"]]
    hits = {n: v for n, v in ids.items() if v and id_pattern(v).search(p)}
    assert not hits, f"identifier leak: {hits}"


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["case_id"])
def overlap_runs(span_text, forbidden_shingles):
    """Maximal runs of span words covered by any shingle shared with the forbidden text,
    returned as the exact substrings of span_text."""
    toks = [(m.group().lower(), m.start(), m.end()) for m in re.finditer(r"\w+", span_text)]
    covered = [False] * len(toks)
    for i in range(len(toks) - K + 1):
        if " ".join(t[0] for t in toks[i:i + K]) in forbidden_shingles:
            for j in range(i, i + K):
                covered[j] = True
    runs, i = [], 0
    while i < len(toks):
        if covered[i]:
            j = i
            while j + 1 < len(toks) and covered[j + 1]:
                j += 1
            runs.append(span_text[toks[i][1]:toks[j][2]])
            i = j + 1
        else:
            i += 1
    return runs


ALLOWED_RUNS = {(a["case_id"], a["source"], a["span"], a["text"]) for a in ALLOW}


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["case_id"])
def test_no_text_overlap(case):
    """Every overlapping run must be allowlisted as that exact substring, for this case,
    source file and prompt section."""
    _, texts = MATERIAL[case["case_id"]]
    spans = {"instructions": case["task_instructions"], "submission": case["submission_text"]}
    unallowed = []
    for src, t in texts.items():
        ts = shingles(t)
        for span, span_text in spans.items():
            for run in overlap_runs(span_text, ts):
                allowed = (case["case_id"], src, span, run) in ALLOWED_RUNS
                OVERLAPS.append({"case_id": case["case_id"], "finding": case["finding_slug"], "source": src,
                                 "span": span, "text": run, "allowlisted": allowed})
                if not allowed:
                    unallowed.append((src, span, run[:120]))
    assert not unallowed, f"text overlap not allowlisted: {unallowed}"


def overlaps_out_path():
    import tempfile
    return os.environ.get("LEAKAGE_OVERLAPS_OUT") or os.path.join(tempfile.gettempdir(), "leakage_overlaps.json")


def teardown_module(module):
    path = overlaps_out_path()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    json.dump(OVERLAPS, open(path, "w"), indent=1)
