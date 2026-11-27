"""Negative controls for scripts/check_run_provenance.py: planted bad records must be caught."""
import importlib.util
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("prov", os.path.join(ROOT, "scripts", "check_run_provenance.py"))
prov = importlib.util.module_from_spec(spec); spec.loader.exec_module(prov)

GOOD = {"model": "glm-5.2", "model_id": "glm-5.2", "case_id": "c", "max_tokens": 8192, "status": "ok",
        "reasoning_mode": "on_via_params", "reasoning_request_params": {"reasoning_effort": "medium"},
        "temperature_sent": 0, "temperature_note": None, "ts": "2026-11-24T10:00:00+00:00",
        "response": "reasoning...\nVERDICT: FAIL", "parsed": "fail", "finish_reason": "stop"}


def test_good_record_passes():
    assert prov.param_mismatches(GOOD, "raw.jsonl") == []
    assert prov.reparse(GOOD) == GOOD["parsed"]


def test_planted_param_mismatches_caught():
    bad = [{**GOOD, "model_id": "glm-5.3"}, {**GOOD, "max_tokens": 16384}, {**GOOD, "temperature_sent": 0.7},
           {**GOOD, "reasoning_request_params": {}}, {**GOOD, "replicate": 2},
           {**GOOD, "model_id": "gemini-3.5-flash", "ts": "2026-11-25T10:00:00+00:00"}]
    for r in bad:
        assert prov.param_mismatches(r, "raw.jsonl"), r
    assert prov.param_mismatches(GOOD, "raw_cap32k.jsonl")  # cap32k file must have 32,768


def test_planted_verdict_mismatch_caught():
    assert prov.reparse({**GOOD, "parsed": "pass"}) != "pass"
    assert prov.reparse({**GOOD, "finish_reason": "length"}) == "invalid"
