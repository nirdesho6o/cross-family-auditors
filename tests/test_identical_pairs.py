"""PREREG s11 2026-12-26: identical replicate pairs (count-only script, retest table). Synthetic records only."""
import json
import os
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from analysis import data as D, report as RP  # noqa: E402
from auditors import run as R  # noqa: E402
from scripts import count_identical_pairs as C  # noqa: E402


def rec(case, text, model="m", sh="s", status="ok"):
    return {"model": model, "case_id": case, "prompt_hash": "p", "settings_hash": sh, "status": status, "response": text,
            "parsed": "fail", "replicate": 1}


def write(d, one, two):
    for f, rs in (("raw.jsonl", one), ("raw_rep2.jsonl", two)):
        (d / f).write_text("".join(json.dumps(r) + "\n" for r in rs))


def test_count_ignores_empty_errors_other_settings_and_unpaired(tmp_path):
    write(tmp_path, [rec("a", "same"), rec("b", "x"), rec("c", ""), rec("d", "one only"), rec("e", "z", sh="old"),
                     rec("f", None, status="error")],
          [rec("a", "same"), rec("b", "y"), rec("c", ""), rec("e", "z", sh="old"), rec("f", None, status="error")])
    assert C.count(str(tmp_path), {"m": "s", "none": "s"}) == {"m": (3, 1), "none": (0, 0)}


def test_script_prints_two_numbers_per_model_and_writes_nothing(tmp_path, monkeypatch, capsys):
    write(tmp_path, [rec("SECRETCASE", "SECRETTEXT")], [rec("SECRETCASE", "SECRETTEXT")])
    monkeypatch.setattr(R, "DEEPSWE_DIR", str(tmp_path))
    monkeypatch.setattr(R, "load_config", lambda **k: {"m": {}})
    monkeypatch.setattr(R, "settings_hash", lambda m: "s")
    C.main()
    o = capsys.readouterr()
    assert o.out == "model pairs identical_nonempty\nm 1 1\n" and o.err == ""
    assert sorted(os.listdir(tmp_path)) == ["raw.jsonl", "raw_rep2.jsonl"]


def test_script_failure_shows_only_the_exception_type(tmp_path, monkeypatch, capsys):
    (tmp_path / "raw.jsonl").write_text('{"model": "SECRETTEXT')
    monkeypatch.setattr(R, "DEEPSWE_DIR", str(tmp_path))
    try:
        C.main()
        raise AssertionError("no failure")
    except SystemExit as e:
        assert str(e) == "failed: JSONDecodeError"


def test_verdict_digests_and_identical_pairs():
    g = {}
    D.verdicts_from_records([rec("a", "t"), rec("b", " ")], ["m"], ["a", "b"], {"a": "p", "b": "p"}, {"m": "s"}, digests=g)
    assert g["m", "a"] and g["m", "b"] is None
    r1, r2, _ = RP.synthetic_inputs()
    m = "glm-5.2"
    assert D.identical_pairs(r1, r2, m, "bfcl") is None
    r1.meta["digests"] = {(m, c): "h" for c in r1.case_ids}
    r2.meta["digests"] = {(m, c): "h" if i < 5 else None if i < 8 else "k" for i, c in enumerate(r2.case_ids)}
    r2.verdicts[m][0] = None                                         # no response in run 2: not a pair
    assert D.identical_pairs(r1, r2, m, "bfcl") == (4, len(r1.case_ids) - 1)
    assert D.identical_pairs(r1, r2, m, "deepswe") == (0, 0)


def test_report_marks_gemma_not_estimable_even_when_runs_agree():
    r1, r2, capped = RP.synthetic_inputs()
    r2.verdicts["gemma-4-31b-it"] = r1.verdicts["gemma-4-31b-it"].copy()
    for d in (r1, r2):
        d.meta["digests"] = {(m, c): f"{m}{c}" if m.startswith("gemma") else f"{id(d)}{c}" for m in d.verdicts for c in d.case_ids}
    th = {**json.load(open(os.path.join(ROOT, "analysis", "thresholds.json"))), "n_boot": 0}
    text = RP.build(r1, r2, th, capped)
    RP.CI_NOTES.clear()
    n = len(r1.case_ids)
    sec = text.split("test–retest (run 1 vs replicate 2, same model)")[1].split("gemini / gemma pair")[0]
    row = [l for l in sec.splitlines() if l.startswith("| gemma-4-31b-it |")]
    assert len(row) == 1 and row[0].count("not estimable") == 3 and f"| {n}/{n} | – |" in row[0]
    other = [l for l in sec.splitlines() if l.startswith("| glm-5.2 |")][0]
    assert "not estimable" not in other and f"| 0/{n} | – |" in other
    assert "ceiling not estimable" in [l for l in sec.splitlines() if l.startswith("- gemini-3.5-flash / gemma") or l.startswith("- gemma")][0]
