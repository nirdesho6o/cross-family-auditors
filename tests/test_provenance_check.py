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


# ---------------------------------------------------------------- review-2 #9: checks independent of the record

def test_switchable_list_comes_from_config():
    # the five original switchable models plus the six added by PREREG s11 2026-12-15
    assert prov.SWITCHABLE == ["deepseek-v4-flash", "glm-5.2", "glm-5.3-flash", "gpt-5.4", "gpt-5.4-mini",
                               "mistral-large-4-0", "mistral-small-2603", "nemotron-3-super", "nemotron-3-ultra",
                               "qwen3.5-397b", "qwen3.8-27b"]


def test_switchable_model_recorded_as_always_on_is_caught():
    """A switchable slot (config on_via_params) recorded as always_on with no params passed the old check,
    which trusted the record's own reasoning_mode."""
    r = {**GOOD, "reasoning_mode": "always_on", "reasoning_request_params": {}}
    issues = prov.param_mismatches(r, "raw.jsonl")
    assert any("!= config 'on_via_params'" in i for i in issues) and any("sent no reasoning params" in i for i in issues)


def test_reasoning_off_values_are_caught():
    for params in ({"reasoning_effort": "none"}, {"reasoning_effort": "OFF"}, {"thinking": {"type": "disabled"}},
                   {"enable_thinking": False}, {"thinking_budget": 0}):
        issues = prov.param_mismatches({**GOOD, "reasoning_request_params": params}, "raw.jsonl")
        assert any("turn reasoning off" in i for i in issues), params
    assert not prov.turns_reasoning_off({"reasoning_effort": "medium"}) and not prov.turns_reasoning_off({})


def test_model_slot_to_model_id_mapping_is_checked():
    """glm-5.2's slot recording glm-5.3-flash's ID passed the old check (both IDs are in PREREG s3)."""
    issues = prov.param_mismatches({**GOOD, "model_id": "glm-5.3-flash"}, "raw.jsonl")
    assert any("maps to 'glm-5.2' in config" in i for i in issues)
    assert any("not in config" in i for i in prov.param_mismatches({**GOOD, "model": "glm-9"}, "raw.jsonl"))


def test_params_must_equal_config_and_always_on_slots_pass():
    assert any("!= config" in i for i in prov.param_mismatches(
        {**GOOD, "reasoning_request_params": {"reasoning_effort": "high"}}, "raw.jsonl"))
    gemma = {**GOOD, "model": "gemma-4-31b-it", "model_id": "gemma-4-31b-it", "reasoning_mode": "always_on",
             "reasoning_request_params": {}}
    assert prov.param_mismatches(gemma, "raw.jsonl") == []


def test_temperature_exemption_needs_a_note():
    assert prov.param_mismatches({**GOOD, "temperature_sent": None, "temperature_note": "provider rejected temperature"},
                                 "raw.jsonl") == []
    assert prov.param_mismatches({**GOOD, "temperature_sent": None, "temperature_note": None}, "raw.jsonl")


# ---------------------------------------------------------------- results/extended/ (PREREG s11 2026-12-15)

SMALL = {**GOOD, "model": "mistral-small-2603", "model_id": "mistralai/mistral-small-2603",
         "reasoning_request_params": {"reasoning_effort": "high"}, "served_provider": "Mistral",
         "provider_rate_check": True}
GPT = {**GOOD, "model": "gpt-5.4", "model_id": "gpt-5.4-2026-03-05", "temperature_sent": None,
       "temperature_note": "provider rejected temperature; sent without it (provider default)"}


def test_extended_good_records_pass():
    assert prov.param_mismatches(SMALL, "raw.jsonl", extended=True) == []
    assert prov.param_mismatches({**SMALL, "replicate": 2}, "raw_rep2.jsonl", extended=True) == []
    assert prov.param_mismatches(GPT, "raw.jsonl", extended=True) == []          # unpinned: no provider fields


def test_s11_ids_match_config():
    assert {n: prov.CONFIG[n]["model"] for n in prov.S11_MODELS} == prov.S11_MODELS


def test_extended_wrong_provider_or_unconfirmed_rate_caught():
    for bad, want in (({"served_provider": "baseten"}, "served_provider"), ({"served_provider": None}, "served_provider"),
                      ({"provider_rate_check": False}, "provider_rate_check"),
                      ({"provider_rate_check": None}, "provider_rate_check")):
        issues = prov.param_mismatches({**SMALL, **bad}, "raw.jsonl", extended=True)
        assert any(want in i for i in issues), bad
    # a non-ok record carries no provider fields and is not checked for them
    assert prov.param_mismatches({**SMALL, "status": "error", "served_provider": None}, "raw.jsonl", extended=True) == []


def test_models_only_in_their_own_directory():
    assert any("not in PREREG s11" in i for i in prov.param_mismatches(GOOD, "raw.jsonl", extended=True))
    assert any("not in PREREG §3" in i for i in prov.param_mismatches(GPT, "raw.jsonl"))
    old_route = {**SMALL, "model_id": "mistral-small-2603"}                           # the dropped Mistral API ID
    assert any("not in PREREG s11" in i for i in prov.param_mismatches(old_route, "raw.jsonl", extended=True))
