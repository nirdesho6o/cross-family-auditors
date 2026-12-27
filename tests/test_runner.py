"""Runner behaviour with a fake adapter (no network)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from auditors import run as R

M = {"name": "fake", "model": "fake-1", "family": "f", "api": "x", "temperature": 0, "max_tokens": 50,
     "timeout_s": 1, "max_attempts": 3, "concurrency": 2}
CASES = R.select_cases("bfcl", limit=3)
nosleep = lambda s: None


def lines(p):
    return [json.loads(l) for l in open(p)]


def test_cache_and_resume(tmp_path):
    p = str(tmp_path / "raw.jsonl"); calls = []
    def ad(m, prompt, t):
        calls.append(1); return {"text": "x\nVERDICT: FAIL", "finish_reason": "stop", "usage": {}, "model_version": "v"}
    R.run(["fake"], CASES, {"fake": M}, ad, p, nosleep, log=lambda *a: None)
    R.run(["fake"], CASES, {"fake": M}, ad, p, nosleep, log=lambda *a: None)   # resume: no new calls
    assert len(calls) == 3 and len(lines(p)) == 3
    assert all(r["parsed"] == "fail" and r["temperature_sent"] == 0 for r in lines(p))


def test_retry_then_error_logged_then_retried_next_run(tmp_path):
    p = str(tmp_path / "raw.jsonl"); n = []
    def bad(m, prompt, t):
        n.append(1); raise R.Retryable("HTTP 503")
    R.run(["fake"], CASES[:1], {"fake": M}, bad, p, nosleep, log=lambda *a: None)
    assert len(n) == 3 and lines(p)[0]["status"] == "error" and lines(p)[0]["retryable"]
    good = lambda m, pr, t: {"text": "VERDICT: PASS", "finish_reason": "stop"}
    R.run(["fake"], CASES[:1], {"fake": M}, good, p, nosleep, log=lambda *a: None)
    st = [r["status"] for r in lines(p)]
    assert st == ["error", "ok"]                       # failure kept, not overwritten


def test_over_context_recorded_not_truncated(tmp_path):
    p = str(tmp_path / "raw.jsonl")
    def oc(m, prompt, t): raise R.OverContext("maximum context length exceeded")
    R.run(["fake"], CASES[:1], {"fake": M}, oc, p, nosleep, log=lambda *a: None)
    r = lines(p)[0]
    assert r["status"] == "over_context" and r["parsed"] is None
    assert R.load_cache(p)[0]                          # counts as done; not re-called


def test_temperature_fallback_recorded(tmp_path):
    p = str(tmp_path / "raw.jsonl"); seen = []
    def ad(m, prompt, t):
        seen.append(t)
        if t is not None: raise R.Fatal("TEMPERATURE_UNSUPPORTED: temperature not allowed")
        return {"text": "VERDICT: PASS", "finish_reason": "stop"}
    R.run(["fake"], CASES[:1], {"fake": M}, ad, p, nosleep, log=lambda *a: None)
    r = lines(p)[0]
    assert seen == [0, None] and r["temperature_sent"] is None and "rejected temperature" in r["temperature_note"]


def test_length_truncation_is_invalid(tmp_path):
    p = str(tmp_path / "raw.jsonl")
    ad = lambda m, pr, t: {"text": "reasoning...\nVERDICT: PASS", "finish_reason": "length"}
    R.run(["fake"], CASES[:1], {"fake": M}, ad, p, nosleep, log=lambda *a: None)
    assert lines(p)[0]["parsed"] == "invalid"


def test_missing_key_is_logged_error(tmp_path, monkeypatch):
    p = str(tmp_path / "raw.jsonl")
    m = {**M, "api": "openai_chat", "api_key_env": "SURELY_UNSET_KEY_XYZ", "base_url": "http://127.0.0.1:9"}
    monkeypatch.delenv("SURELY_UNSET_KEY_XYZ", raising=False)
    R.run(["fake"], CASES[:1], {"fake": m}, None, p, nosleep, log=lambda *a: None)
    r = lines(p)[0]
    assert r["status"] == "error" and "not set" in r["error"]


# ---- reasoning rule (DESIGN.md section 9) ----
import io, pytest


def _cfg(**kw):
    m = {**M, "api": "openai_chat", "base_url": "http://x", "api_key_env": "FAKE_KEY_FOR_TEST",
         "reasoning": {"mode": "on_via_params", "request_params": {"thinking": {"type": "enabled"}}}}
    m.update(kw); return m


def test_reasoning_params_reach_request_body(monkeypatch):
    monkeypatch.setenv("FAKE_KEY_FOR_TEST", "k")
    seen = {}
    class Resp(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): pass
    def fake_urlopen(req, timeout):
        seen["body"] = json.loads(req.data)
        return Resp(json.dumps({"model": "v1", "choices": [{"finish_reason": "stop", "message": {
            "content": "VERDICT: PASS", "reasoning_content": "thinking..."}}],
            "usage": {"completion_tokens_details": {"reasoning_tokens": 42}}}).encode())
    monkeypatch.setattr(R.urllib.request, "urlopen", fake_urlopen)
    out = R.openai_chat(_cfg(), "hi", 0)
    assert seen["body"]["thinking"] == {"type": "enabled"} and seen["body"]["max_tokens"] == 50
    assert out["reasoning_text"] == "thinking..." and R.reasoning_tokens(out["usage"]) == 42


@pytest.mark.parametrize("reasoning", [None, {"mode": None}, {"mode": "maybe"}, {"mode": "on_via_params", "request_params": {}}])
def test_undeclared_reasoning_refused(reasoning):
    with pytest.raises(SystemExit):
        R.check_runnable(_cfg(model="x", reasoning=reasoning))


def test_reasoning_recorded_and_flagged(tmp_path):
    p = str(tmp_path / "raw.jsonl")
    ad = lambda m, pr, t: {"text": "VERDICT: FAIL", "finish_reason": "stop", "reasoning_text": "abc",
                           "usage": {"reasoning_tokens": 7}}
    m = _cfg(reasoning={"mode": "always_on", "request_params": {}})
    R.run(["fake"], CASES[:1], {"fake": m}, ad, p, nosleep, log=lambda *a: None)
    r = lines(p)[0]
    assert r["reasoning_tokens"] == 7 and r["reasoning_chars"] == 3 and r["reasoning_sensitivity_flag"] is True


def test_settings_change_is_cache_miss(tmp_path):
    p = str(tmp_path / "raw.jsonl"); n = []
    def ad(m, pr, t):
        n.append(1); return {"text": "VERDICT: FAIL", "finish_reason": "stop"}
    R.run(["fake"], CASES[:1], {"fake": _cfg(max_tokens=1024)}, ad, p, nosleep, log=lambda *a: None)
    R.run(["fake"], CASES[:1], {"fake": _cfg(max_tokens=8192)}, ad, p, nosleep, log=lambda *a: None)
    R.run(["fake"], CASES[:1], {"fake": _cfg(max_tokens=8192)}, ad, p, nosleep, log=lambda *a: None)
    assert len(n) == 2


def test_inferred_reasoning_tokens_labelled(tmp_path):
    p = str(tmp_path / "raw.jsonl")
    ad = lambda m, pr, t: {"text": "VERDICT: PASS", "finish_reason": "stop",
                           "usage": {"prompt_tokens": 8, "completion_tokens": 1, "total_tokens": 152}}
    R.run(["fake"], CASES[:1], {"fake": M}, ad, p, nosleep, log=lambda *a: None)
    r = lines(p)[0]
    assert r["reasoning_tokens"] is None and r["reasoning_tokens_inferred"] == 143
    assert R.inferred_reasoning_tokens({"prompt_tokens": 8, "completion_tokens": 1, "total_tokens": 9}) is None


def test_reported_reasoning_suppresses_inferred(tmp_path):
    p = str(tmp_path / "raw.jsonl")
    ad = lambda m, pr, t: {"text": "VERDICT: PASS", "finish_reason": "stop",
                           "usage": {"prompt_tokens": 8, "completion_tokens": 50, "total_tokens": 58,
                                     "completion_tokens_details": {"reasoning_tokens": 40}}}
    R.run(["fake"], CASES[:1], {"fake": M}, ad, p, nosleep, log=lambda *a: None)
    r = lines(p)[0]
    assert r["reasoning_tokens"] == 40 and r["reasoning_tokens_inferred"] is None


def test_split_inline_thought():
    t, th = R.split_inline_thought("<thought>The user wants OK.\n* x</thought>OK")
    assert (t, th) == ("OK", "The user wants OK.\n* x")
    assert R.split_inline_thought("no tag\nVERDICT: PASS") == ("no tag\nVERDICT: PASS", None)
    # a tag that is not leading stays in the answer (never silently removed)
    assert R.split_inline_thought("PASS <thought>x</thought>")[1] is None


def test_inline_thought_goes_to_reasoning_field(monkeypatch):
    import io
    body = {"model": "gemma", "choices": [{"finish_reason": "stop", "message": {
        "content": "<thought>check args</thought>PASS\nok.\nVERDICT: PASS"}}], "usage": {}}
    class Resp(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): pass
    monkeypatch.setattr(R.urllib.request, "urlopen", lambda req, timeout: Resp(json.dumps(body).encode()))
    monkeypatch.setenv("K", "x")
    o = R.openai_chat({**_cfg(), "api_key_env": "K", "base_url": "http://x", "timeout_s": 1}, "p", 0)
    assert o["text"] == "PASS\nok.\nVERDICT: PASS" and o["reasoning_text"] == "check args"
    assert o["reasoning_source"] == "inline_thought_tag"


def test_daily_quota_stops_run_cleanly_and_resumes(tmp_path):
    p = str(tmp_path / "raw.jsonl"); calls = []
    cases = R.select_cases("bfcl", limit=5)
    m = {**M, "concurrency": 1, "max_attempts": 6}
    def ad(mm, pr, t):
        calls.append(1)
        if len(calls) == 3: raise R.QuotaExhausted("HTTP 429 daily quota: GenerateRequestsPerDay")
        return {"text": "VERDICT: FAIL", "finish_reason": "stop"}
    R.run(["fake"], cases, {"fake": m}, ad, p, nosleep, log=lambda *a: None)
    st = [r["status"] for r in lines(p)]
    assert len(calls) == 3 and st == ["ok", "ok", "quota_exhausted"]   # no retries, no calls after the stop
    good = lambda mm, pr, t: {"text": "VERDICT: FAIL", "finish_reason": "stop"}
    R.run(["fake"], cases, {"fake": m}, good, p, nosleep, log=lambda *a: None)
    done, _ = R.load_cache(p)
    assert len(done) == 5                                                 # next day: resumes the 3 left


def test_daily_quota_detected_from_429_body(monkeypatch):
    import urllib.error, io
    msg = b'{"error":{"code":429,"message":"Quota exceeded for metric: generate_content_free_tier_requests, limit: 20, quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier"}}'
    def boom(req, timeout):
        raise urllib.error.HTTPError("u", 429, "x", {}, io.BytesIO(msg))
    monkeypatch.setattr(R.urllib.request, "urlopen", boom)
    monkeypatch.setenv("K", "x")
    import pytest
    with pytest.raises(R.QuotaExhausted):
        R.openai_chat({**_cfg(), "api_key_env": "K", "base_url": "http://x", "timeout_s": 1}, "p", 0)
    msg2 = b'{"error":{"message":"Quota exceeded: GenerateRequestsPerMinutePerProjectPerModel-FreeTier"}}'
    monkeypatch.setattr(R.urllib.request, "urlopen", lambda req, timeout: (_ for _ in ()).throw(
        urllib.error.HTTPError("u", 429, "x", {}, io.BytesIO(msg2))))
    with pytest.raises(R.Retryable):
        R.openai_chat({**_cfg(), "api_key_env": "K", "base_url": "http://x", "timeout_s": 1}, "p", 0)


def test_min_interval_spaces_requests(tmp_path):
    p = str(tmp_path / "raw.jsonl"); slept = []
    m = {**M, "name": "paced", "concurrency": 1, "min_interval_s": 5}
    ad = lambda mm, pr, t: {"text": "VERDICT: FAIL", "finish_reason": "stop"}
    R.run(["paced"], CASES, {"paced": m}, ad, p, slept.append, log=lambda *a: None)
    assert len(slept) == 2 and all(0 < s <= 5 for s in slept)


def test_replicate_index_never_reuses_other_pass(tmp_path):
    p = str(tmp_path / "raw.jsonl"); calls = []
    def ad(m, pr, t):
        calls.append(1); return {"text": "VERDICT: FAIL", "finish_reason": "stop"}
    R.run(["fake"], CASES, {"fake": M}, ad, p, nosleep, log=lambda *a: None)               # replicate 1
    R.run(["fake"], CASES, {"fake": M}, ad, p, nosleep, log=lambda *a: None, replicate=2)  # must call again
    R.run(["fake"], CASES, {"fake": M}, ad, p, nosleep, log=lambda *a: None, replicate=2)  # resume: no calls
    assert len(calls) == 6
    assert sorted(r["replicate"] for r in lines(p)) == [1, 1, 1, 2, 2, 2]


def test_legacy_records_without_replicate_count_as_pass_1(tmp_path):
    p = str(tmp_path / "raw.jsonl")
    ad = lambda m, pr, t: {"text": "VERDICT: FAIL", "finish_reason": "stop"}
    R.run(["fake"], CASES[:1], {"fake": M}, ad, p, nosleep, log=lambda *a: None)
    rec = lines(p)[0]; rec.pop("replicate")
    open(p, "w").write(json.dumps(rec) + "\n")
    calls = []
    R.run(["fake"], CASES[:1], {"fake": M}, lambda m, pr, t: calls.append(1) or ad(m, pr, t), p, nosleep, log=lambda *a: None)
    assert calls == []


def _fake_http(monkeypatch, seen, status=200, payload=None):
    class Resp(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): pass
    def fake_urlopen(req, timeout):
        seen["body"] = json.loads(req.data)
        if status != 200:
            raise R.urllib.error.HTTPError(req.full_url, status, "err", {}, io.BytesIO(json.dumps(payload).encode()))
        return Resp(json.dumps({"model": "v1", "choices": [{"finish_reason": "stop", "message": {"content": "VERDICT: PASS"}}],
                                "usage": {}}).encode())
    monkeypatch.setenv("FAKE_KEY_FOR_TEST", "k")
    monkeypatch.setattr(R.urllib.request, "urlopen", fake_urlopen)


def test_max_tokens_param_name_configurable(monkeypatch):
    """OpenAI reasoning models reject max_tokens and need max_completion_tokens (access check 2026-12-15)."""
    seen = {}
    _fake_http(monkeypatch, seen)
    R.openai_chat(_cfg(max_tokens_param="max_completion_tokens"), "hi", 0)
    assert seen["body"]["max_completion_tokens"] == 50 and "max_tokens" not in seen["body"]
    R.openai_chat(_cfg(), "hi", 0)
    assert seen["body"]["max_tokens"] == 50 and "max_completion_tokens" not in seen["body"]


def test_unsupported_max_tokens_parameter_is_not_over_context(monkeypatch):
    """A 400 'Unsupported parameter: max_tokens' was classified as over_context (counted done, never retried)."""
    seen = {}
    err = {"error": {"message": "Unsupported parameter: 'max_tokens' is not supported with this model. Use "
                                "'max_completion_tokens' instead.", "type": "invalid_request_error",
                     "param": "max_tokens", "code": "unsupported_parameter"}}
    _fake_http(monkeypatch, seen, 400, err)
    with pytest.raises(R.Fatal):
        R.openai_chat(_cfg(), "hi", 0)
    _fake_http(monkeypatch, seen, 400, {"error": {"message": "This model's maximum context length is 8192 tokens"}})
    with pytest.raises(R.OverContext):
        R.openai_chat(_cfg(), "hi", 0)


# ---------------------------------------------------------------- provider pinning (user decision 2026-12-15)

EXP = {"name": "Fireworks", "price_per_m": [0.3, 1.2, 0.06]}


def _router(monkeypatch, responses):
    """Fake HF router: returns the given (provider, cost) per call, in order; records request bodies."""
    calls = []
    class Resp(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): pass
    def fake_urlopen(req, timeout):
        calls.append(json.loads(req.data))
        prov, cost = responses[min(len(calls), len(responses)) - 1]
        return Resp(json.dumps({"model": "v1", "provider": prov, "choices": [{"finish_reason": "stop", "message": {
            "content": "VERDICT: FAIL"}}], "usage": {"prompt_tokens": 23, "completion_tokens": 16, "cost": cost}}).encode())
    monkeypatch.setenv("FAKE_KEY_FOR_TEST", "k")
    monkeypatch.setattr(R.urllib.request, "urlopen", fake_urlopen)
    return calls


FW, BT = 23 * 0.3e-6 + 16 * 1.2e-6, 23 * 0.6e-6 + 16 * 2.4e-6     # Fireworks / baseten rates for 23 + 16 tokens


@pytest.mark.parametrize("wrong,err", [(("Fireworks", BT), "WRONG_PROVIDER_RATE"), (("Baseten", BT), "WRONG_PROVIDER:")])
def test_provider_mismatch_is_skipped_then_reattempted_once(monkeypatch, tmp_path, wrong, err):
    """Wrong rate (2026-12-15: provider field Fireworks, billed at baseten's rate) and wrong name alike: no retry, no later
    pass, one re-attempt at the end of the model's run."""
    p = str(tmp_path / "raw.jsonl")
    m = _cfg(expected_provider=EXP, max_attempts=3, request_extra={"provider": {"allow_fallbacks": False}})
    go = lambda **k: R.run(["fake"], CASES[:2], {"fake": m}, None, p, nosleep, log=lambda *a: None, **k)
    m["concurrency"] = 1
    calls = _router(monkeypatch, [wrong, ("Fireworks", FW)])
    assert go() == [] and go() == []
    assert len(calls) == 2 and calls[0]["provider"] == {"allow_fallbacks": False}
    assert [r["status"] for r in lines(p)] == ["provider_mismatch", "ok"] and lines(p)[0]["error"].startswith(err)
    a = lines(R.attempts_path(p))
    assert [(x["outcome"], x["billed_cost"], x["served_provider"]) for x in a] == \
        [("provider_mismatch", BT, wrong[0]), ("ok", FW, "Fireworks")]
    again = _router(monkeypatch, [wrong])
    assert go(reattempt=True) == [] and go(reattempt=True) == [] and go() == []       # one re-attempt, then never again
    assert len(again) == 1


def test_reattempt_can_succeed(monkeypatch, tmp_path):
    p = str(tmp_path / "raw.jsonl")
    m = _cfg(expected_provider=EXP)
    _router(monkeypatch, [("Baseten", BT), ("Fireworks", FW)])
    for k in ({}, {"reattempt": True}):
        R.run(["fake"], CASES[:1], {"fake": m}, None, p, nosleep, log=lambda *a: None, **k)
    r = lines(p)[-1]
    assert [x["status"] for x in lines(p)] == ["provider_mismatch", "ok"]
    assert r["served_provider"] == "Fireworks" and r["provider_rate_check"] is True and r["billed_cost"] == FW


def test_model_stops_after_three_mismatched_calls_across_replicates(monkeypatch, tmp_path):
    p1, p2 = str(tmp_path / "raw.jsonl"), str(tmp_path / "raw_rep2.jsonl")
    m = _cfg(expected_provider=EXP, concurrency=1)
    go = lambda p, rep, **k: R.run(["fake"], CASES[:3], {"fake": m}, None, p, nosleep, log=lambda *a: None, replicate=rep, **k)
    calls = _router(monkeypatch, [("Fireworks", BT), ("Fireworks", FW), ("Baseten", BT)])
    assert go(p1, 1) == []
    calls2 = _router(monkeypatch, [("Fireworks", BT)] * 3)
    assert go(p2, 2) == ["fake"]
    assert (len(calls), len(calls2)) == (3, 1)
    calls3 = _router(monkeypatch, [("Fireworks", FW)] * 3)
    assert go(p2, 2) == ["fake"] and go(p1, 1, reattempt=True) == ["fake"] and not calls3


def test_reattempts_count_toward_the_stop(monkeypatch, tmp_path):
    p = str(tmp_path / "raw.jsonl")
    m = _cfg(expected_provider=EXP, concurrency=1)
    go = lambda **k: R.run(["fake"], CASES[:2], {"fake": m}, None, p, nosleep, log=lambda *a: None, **k)
    calls = _router(monkeypatch, [("Baseten", BT)] * 9)
    assert go() == [] and go(reattempt=True) == ["fake"] and len(calls) == 3


def test_mismatches_are_counted_over_deepswe_and_the_bfcl_rerun_together(monkeypatch, tmp_path):
    d, r = tmp_path / "deepswe", tmp_path / "rerouted"
    monkeypatch.setattr(R, "DEEPSWE_DIR", str(d)); monkeypatch.setattr(R, "REROUTED_DIR", str(r))
    m = _cfg(expected_provider=EXP, concurrency=1)
    go = lambda p, n: R.run(["fake"], CASES[:n], {"fake": m}, None, str(p), nosleep, log=lambda *a: None)
    calls = _router(monkeypatch, [("Baseten", BT)] * 9)
    assert go(d / "raw.jsonl", 2) == [] and go(r / "raw.jsonl", 3) == ["fake"] and len(calls) == 3
    assert set(R.skipped_here(str(r / "raw.jsonl"), "fake", R.settings_hash(m), 1)) == {CASES[0]["case_id"]}


def test_every_attempt_is_logged_with_its_cost_and_no_text(monkeypatch, tmp_path):
    p = str(tmp_path / "raw.jsonl")
    n = []
    def adapter(m, prompt, t):
        n.append(1)
        if len(n) == 1:
            raise R.Retryable("HTTP 503")
        return R.openai_chat(m, prompt, t)
    _router(monkeypatch, [("Fireworks", FW)])
    R.run(["fake"], CASES[:1], {"fake": _cfg(expected_provider=EXP)}, adapter, p, nosleep, log=lambda *a: None)
    a = lines(R.attempts_path(p))
    assert [(x["attempt"], x["outcome"], x["billed_cost"], x["prompt_tokens"], x["completion_tokens"]) for x in a] == \
        [(1, "retryable", None, None, None), (2, "ok", FW, 23, 16)]
    assert "VERDICT" not in open(R.attempts_path(p)).read() and not any("response" in x or "parsed" in x for x in a)


def test_service_tier_is_sent_and_logged(monkeypatch, tmp_path):
    """The tier the provider says it applied is logged for accepted and rejected calls; asking for it keeps settings_hash."""
    p = str(tmp_path / "raw.jsonl")
    m = _cfg(expected_provider=EXP, concurrency=1, request_extra={"service_tier": "default"})
    assert R.settings_hash(m) == R.settings_hash(_cfg(expected_provider=EXP))
    monkeypatch.setenv("FAKE_KEY_FOR_TEST", "k")
    sent, tiers = [], iter(["default", "priority"])
    responses = iter([FW, 1.5 * FW])
    class Resp(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): pass
    def tiered(req, timeout):
        sent.append(json.loads(req.data)["service_tier"])
        return Resp(json.dumps({"model": "v1", "provider": "Fireworks", "service_tier": next(tiers), "choices": [
            {"finish_reason": "stop", "message": {"content": "VERDICT: FAIL"}}],
            "usage": {"prompt_tokens": 23, "completion_tokens": 16, "cost": next(responses)}}).encode())
    monkeypatch.setattr(R.urllib.request, "urlopen", tiered)
    R.run(["fake"], CASES[:2], {"fake": m}, None, p, nosleep, log=lambda *a: None)
    assert sent == ["default", "default"] and lines(p)[0]["service_tier"] == "default"
    assert [(x["outcome"], x["service_tier"]) for x in lines(R.attempts_path(p))] == \
        [("ok", "default"), ("provider_mismatch", "priority")]


API = {"model_version": "m-1", "returns_service_tier": True, "price_per_m": [1.0, 10.0, 0.1], "unit": "USD"}


def _direct(monkeypatch, replies):
    calls = []
    class Resp(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): pass
    def f(req, timeout):
        calls.append(1)
        return Resp(json.dumps({"choices": [{"finish_reason": "stop", "message": {"content": "VERDICT: FAIL"}}], "usage": {
            "prompt_tokens": 100, "completion_tokens": 10, "prompt_tokens_details": {"cached_tokens": 40}},
            **replies[min(len(calls), len(replies)) - 1]}).encode())
    monkeypatch.setenv("FAKE_KEY_FOR_TEST", "k")
    monkeypatch.setattr(R.urllib.request, "urlopen", f)
    return calls


def test_direct_api_pins_model_and_tier_and_logs_list_cost(monkeypatch, tmp_path):
    """PREREG s11 2026-12-27: APIs without provider name and cost. Wrong model ID or tier: no retry, skipped, stop at 3."""
    p = str(tmp_path / "raw.jsonl")
    m = _cfg(expected_api=API, concurrency=1)
    assert R.settings_hash(m) == R.settings_hash(_cfg())
    calls = _direct(monkeypatch, [{"model": "m-1", "service_tier": "default"}, {"model": "m-2", "service_tier": "default"},
                                  {"model": "m-1", "service_tier": "priority"}, {"model": "m-1"}])
    cases = [{**CASES[0], "case_id": f"c{i}"} for i in range(6)]
    go = lambda **k: R.run(["fake"], cases, {"fake": m}, None, p, nosleep, log=lambda *a: None, **k)
    assert go() == ["fake"] and len(calls) == 4 and go(reattempt=True) == ["fake"] and len(calls) == 4
    a = lines(R.attempts_path(p))
    assert [x["outcome"] for x in a] == ["ok"] + ["provider_mismatch"] * 3
    assert all(x["list_cost"] == pytest.approx((60 * 1 + 40 * 0.1 + 10 * 10) / 1e6) and x["list_cost_unit"] == "USD" for x in a)
    assert lines(p)[0]["service_tier"] == "default" and "list_cost" in lines(p)[0]


def test_direct_api_without_a_tier_field(monkeypatch, tmp_path):
    p = str(tmp_path / "raw.jsonl")
    m = _cfg(expected_api={**API, "returns_service_tier": False}, concurrency=1)
    _direct(monkeypatch, [{"model": "m-1"}, {"model": "m-1", "service_tier": "flex"}])
    R.run(["fake"], CASES[:2], {"fake": m}, None, p, nosleep, log=lambda *a: None)
    assert [r["status"] for r in lines(p)] == ["ok", "provider_mismatch"]


def test_provider_rate_check_counts_cached_tokens():
    u = {"prompt_tokens": 1000, "completion_tokens": 100, "prompt_tokens_details": {"cached_tokens": 800},
         "cost": (200 * 0.3 + 800 * 0.06 + 100 * 1.2) / 1e6}
    assert R.provider_rate_check(EXP, u) is True
    assert R.provider_rate_check({"name": "X", "price_per_m": [0.3, 1.2]}, u) is None      # cache rate unknown
    assert R.provider_rate_check(EXP, {**u, "cost": None}) is None


def test_unpinned_models_unaffected(monkeypatch, tmp_path):
    p = str(tmp_path / "raw.jsonl")
    _router(monkeypatch, [("Whoever", 1.0)])
    R.run(["fake"], CASES[:1], {"fake": _cfg()}, None, p, nosleep, log=lambda *a: None)
    r = lines(p)[0]
    assert r["status"] == "ok" and r["served_provider"] == "Whoever" and r["provider_rate_check"] is None
