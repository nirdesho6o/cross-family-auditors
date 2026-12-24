"""PREREG s11 2026-12-25: OpenRouter credit floor and tier pin. No network."""
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from auditors import run as R  # noqa: E402
from scripts import openrouter_queue as Q  # noqa: E402

CFG = R.load_config(routes=R.ROUTES)
CASES = R.select_cases("deepswe")
OK = {"text": "VERDICT: PASS", "finish_reason": "stop", "usage": {}}


def go(monkeypatch, tmp_path, credit):
    monkeypatch.setattr(R, "DEEPSWE_DIR", str(tmp_path / "deepswe"))
    monkeypatch.setattr(R, "openrouter_credit", credit)
    raw, calls = str(tmp_path / "deepswe" / "raw.jsonl"), []
    m = R.with_credit_floor(CFG["mistral-small-2603"])
    R.run([m["name"]], CASES[:5], {m["name"]: m}, lambda *a: calls.append(1) or OK, raw, lambda s: None, lambda *a: None)
    return calls, R.load_keys(raw), len(R.done_keys(raw))


def test_stops_below_the_floor_before_the_call(monkeypatch, tmp_path):
    seen = iter([0.12, 0.10, 0.0999])
    calls, recs, done = go(monkeypatch, tmp_path, lambda: next(seen))
    assert len(calls) == done == 2 and [r["status"] for r in recs] == ["ok", "ok", "quota_exhausted"]
    assert "CREDIT_FLOOR" in recs[-1]["error"]


def test_no_call_when_credit_cannot_be_read(monkeypatch, tmp_path):
    def bad():
        raise OSError("down")
    calls, recs, done = go(monkeypatch, tmp_path, bad)
    assert not calls and not done and all("CREDIT_UNREADABLE" in r["error"] for r in recs)


def test_floor_only_on_openrouter_models_and_hash_unchanged():
    got = {n: R.with_credit_floor(m) for n, m in CFG.items()}
    assert {n for n, m in got.items() if "credit_floor_usd" in m} == {"mistral-small-2603", "nemotron-3-ultra"}
    assert all(R.settings_hash(got[n]) == R.settings_hash(CFG[n]) for n in CFG)
    assert all(got[n]["concurrency"] == 1 for n in ("mistral-small-2603", "nemotron-3-ultra"))


def test_ultra_excludes_the_spot_tier():
    assert CFG["nemotron-3-ultra"]["request_extra"]["provider"] == {"only": ["fireworks"], "ignore": ["fireworks/spot"], "allow_fallbacks": False}


def test_run_reports_a_credit_stop(monkeypatch, tmp_path):
    def refused(*a):
        raise R.QuotaExhausted("HTTP 402 out of credit")
    m = CFG["nemotron-3-ultra"]
    args = ([m["name"]], CASES[:2], CFG)
    assert R.run(*args, refused, str(tmp_path / "a.jsonl"), lambda s: None, lambda *a: None) == [m["name"]]
    assert R.run(*args, lambda *a: OK, str(tmp_path / "b.jsonl"), lambda s: None, lambda *a: None) == []


def test_queue_starts_no_later_step_after_a_credit_stop(monkeypatch):
    calls = []
    monkeypatch.setattr(sys, "argv", ["q"])
    monkeypatch.setattr(R, "load_dotenv", lambda: None)
    monkeypatch.setattr(R, "openrouter_credit", lambda: 0.14)
    monkeypatch.setattr(Q, "left", lambda *a: (5, 71))
    monkeypatch.setattr(Q.subprocess, "run", lambda c, **k: calls.append(c) or subprocess.CompletedProcess(c, R.EXIT_STOPPED))
    Q.main()
    assert len(calls) == 1
