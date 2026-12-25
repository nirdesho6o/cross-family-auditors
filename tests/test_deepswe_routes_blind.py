"""PREREG s11 2026-12-24: routes, DeepSWE blindness, results/deepswe/ and the daily driver. No network, no real response."""
import datetime as dt
import json
import os
import subprocess
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from analysis import data as D, report as RP, synthetic as S  # noqa: E402
from auditors import run as R  # noqa: E402
from auditors.prompt import prompt_hash, render  # noqa: E402
from scripts import check_run_provenance, completion_stats, deepswe_daily as DD  # noqa: E402

OLD, NEW = R.load_config(), R.load_config(routes=R.ROUTES)
CASES = R.select_cases("deepswe")
ALL = D.ORIGINAL_MODELS + D.EXTENDED_MODELS
quiet = dict(sleep=lambda s: None, log=lambda *a: None)


# ---------------------------------------------------------------- routes

def test_only_the_rerouted_models_change_settings_hash():
    assert {n for n in OLD if R.settings_hash(OLD[n]) != R.settings_hash(NEW[n])} == set(D.REROUTED_MODELS)
    for n in D.REROUTED_MODELS:
        for k in ("reasoning", "temperature", "max_tokens", "family", "name"):
            assert OLD[n][k] == NEW[n][k], (n, k)
        assert NEW[n]["expected_provider"]["name"] and NEW[n]["request_extra"]["provider"]["allow_fallbacks"] is False
    assert NEW["deepseek-v4-flash"]["request_extra"]["service_tier"] == "default"
    assert NEW["gemma-4-31b-it"]["min_interval_s"] == 65 and OLD["gemma-4-31b-it"]["min_interval_s"] == 5


def test_fill_hash_is_the_superseded_openrouter_route():
    routes = json.load(open(R.ROUTES))
    assert D.ULTRA_FILL_HASH == R.settings_hash({**R.load_config()[D.ULTRA], **routes["superseded"][D.ULTRA]})
    assert D.ULTRA_FILL_HASH != R.settings_hash(R.load_config(routes=R.ROUTES)[D.ULTRA])


def test_destinations():
    rr, ds = os.path.join(R.REROUTED_DIR, "raw.jsonl"), os.path.join(R.DEEPSWE_DIR, "raw.jsonl")
    R.check_destination(ds, True, ["glm-5.2"], {"deepswe"})
    R.check_destination(rr, True, ["qwen3.8-27b"], {"bfcl"})
    for bad in ((ds, False, ["glm-5.2"], {"deepswe"}), (R.RAW, True, ["glm-5.2"], {"deepswe"}), (ds, True, ["glm-5.2"], {"bfcl"}),
                (rr, True, ["glm-5.2"], {"bfcl"}), (rr, True, ["gemma-4-31b-it"], {"bfcl"}), (R.RAW, True, ["qwen3.8-27b"], {"bfcl"}),
                (ds, True, ["glm-5.2"], {"bfcl", "deepswe"}), (R.RAW, False, ["glm-5.2"], {"bfcl"}),
                (os.path.join(ROOT, "results", "extended", "raw_rep2.jsonl"), False, ["gpt-5.4"], {"bfcl"})):
        with pytest.raises(SystemExit):
            R.check_destination(*bad)


# ---------------------------------------------------------------- blind collection

@pytest.fixture
def blind(monkeypatch, tmp_path):
    d = tmp_path / "deepswe"
    monkeypatch.setattr(R, "DEEPSWE_DIR", str(d))
    monkeypatch.setattr(R, "labels_frozen", lambda: None)
    return str(d / "raw.jsonl")


def _answer(m, prompt, t):
    return {"text": "SECRET reasoning\nVERDICT: FAIL", "finish_reason": "stop", "usage": {"completion_tokens": 9}}


def test_blind_run_keeps_responses_out_of_keys_and_log(blind):
    out = []
    R.run(["gemma-4-31b-it"], CASES[:3], NEW, _answer, blind, lambda s: None, log=out.append)
    raw = [json.loads(l) for l in open(blind)]
    keys = open(R.keys_path(blind)).read()
    assert len(raw) == 3 and all(r["parsed"] == "fail" and "SECRET" in r["response"] for r in raw)
    for text in (keys, open(R.attempts_path(blind)).read(), "\n".join(out)):
        assert not any(w in text for w in ("SECRET", "VERDICT", "parsed", "usage", "response")), text
    assert all(set(json.loads(l)) <= set(R.KEY_FIELDS) for l in keys.splitlines())


def test_blind_resume_never_reads_the_raw_file(blind):
    R.run(["gemma-4-31b-it"], CASES[:3], NEW, _answer, blind, **quiet)
    open(blind, "w").write("not json\n" * 3)                         # same number of lines, unreadable content
    calls = []
    R.run(["gemma-4-31b-it"], CASES[:4], NEW, lambda *a: calls.append(1) or _answer(*a), blind, **quiet)
    assert len(calls) == 1


def test_key_file_out_of_step_is_refused(blind):
    R.run(["gemma-4-31b-it"], CASES[:2], NEW, _answer, blind, **quiet)
    open(blind, "a").write("{}\n")
    with pytest.raises(RuntimeError, match="3 records but its key file has 2"):
        R.run(["gemma-4-31b-it"], CASES[:2], NEW, _answer, blind, **quiet)


def test_errors_are_retried_and_quota_stops(blind):
    def quota(*a):
        raise R.QuotaExhausted("HTTP 429 daily quota")
    R.run(["gemini-3.5-flash"], CASES[:2], NEW, quota, blind, **quiet)
    assert [r["status"] for r in R.load_keys(blind)] == ["quota_exhausted"] and not R.done_keys(blind)


def test_readers_refuse_the_folder_until_the_tag_exists(blind, monkeypatch, tmp_path):
    R.run(["gemma-4-31b-it"], CASES[:1], NEW, _answer, blind, **quiet)
    d = os.path.dirname(blind)
    def stats():
        monkeypatch.setattr(sys, "argv", ["x", "--benchmark", "deepswe", "--raw", blind, "--out", str(tmp_path / "s.json")])
        completion_stats.main()
    def prov():
        monkeypatch.setattr(sys, "argv", ["x", "--dir", d])
        check_run_provenance.main()
    for read in (lambda: R.load_cache(blind), stats, prov):
        with pytest.raises(PermissionError, match="labels-frozen-deepswe"):
            read()
    monkeypatch.setattr(R, "labels_frozen", lambda: "c0ffee")
    assert len(R.load_cache(blind)[0]) == 1


def test_scripts_reading_records_have_the_guard():
    for s in ("completion_stats", "check_run_provenance", "check_sent_prompts_leakage"):
        assert "refuse_unfrozen(" in open(os.path.join(ROOT, "scripts", s + ".py")).read(), s


# ---------------------------------------------------------------- loader

def test_loader_refuses_deepswe_before_opening_any_response(monkeypatch, tmp_path):
    ok = tmp_path / "APPROVED"; ok.write_text("")
    monkeypatch.setattr(D, "APPROVAL", str(ok))
    monkeypatch.setattr(R, "labels_frozen", lambda: None)
    opened = []
    for fn in ("read_raw_verified", "raw_hashes", "check_raw_manifest"):
        monkeypatch.setattr(D, fn, lambda *a, _f=fn, **k: opened.append(_f))
    with pytest.raises(PermissionError, match="refused until the answerability labels are frozen"):
        D.load_real(("bfcl", "deepswe"), extended=True)
    assert not opened


def test_label_file_must_equal_its_blob_at_the_tag(monkeypatch, tmp_path):
    git = lambda *a: subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)
    f = tmp_path / "data" / "answerability_deepswe_final.jsonl"
    f.parent.mkdir(); f.write_text('{"case_id": "a", "final_label": "no"}\n')
    git("init", "-q"); git("add", "."); git("commit", "-qm", "x")
    for mod in (D, R):
        monkeypatch.setattr(mod, "ROOT", str(tmp_path))
    monkeypatch.setattr(D, "DEEPSWE_ANSWERABILITY", str(f))
    with pytest.raises(PermissionError, match="no tag"):
        D.deepswe_labels()
    git("tag", "labels-frozen-deepswe")
    assert D.deepswe_labels() == {"a": "no"}
    f.write_text('{"case_id": "a", "final_label": "yes"}\n')
    with pytest.raises(PermissionError, match="differs from its blob"):
        D.deepswe_labels()


def test_v3_data_refused_until_pinned():
    if D.FROZEN3_COMMIT is None:
        for w in ("deepswe", "rerouted"):
            with pytest.raises(PermissionError, match="not frozen yet"):
                D.manifest_at_tag_v3(w)


def _rec(m, c, cfg, parsed):
    return {"model": m, "case_id": c["case_id"], "prompt_hash": prompt_hash(render(c)), "settings_hash": R.settings_hash(cfg[m]),
            "replicate": 1, "status": "ok", "parsed": parsed}


def test_loader_takes_each_verdict_from_the_right_route(monkeypatch, tmp_path):
    """Old frozen files say 'fail', the BFCL re-run 'pass', DeepSWE 'invalid', so the source of each verdict shows."""
    ok = tmp_path / "APPROVED"; ok.write_text("")
    monkeypatch.setattr(D, "APPROVAL", str(ok))
    b, s = R.select_cases("bfcl")[0], CASES[0]
    files = {"results": [_rec(m, b, OLD, "fail") for m in D.ORIGINAL_MODELS], "ext": [_rec(m, b, OLD, "fail") for m in D.EXTENDED_MODELS],
             "rerouted": [_rec(m, b, NEW, "pass") for m in D.REROUTED_MODELS], "deepswe": [_rec(m, s, NEW, "invalid") for m in ALL]}
    for name, recs in files.items():
        d = tmp_path / name; d.mkdir()
        (d / "raw.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
        (d / "raw_manifest.json").write_text(json.dumps({"sha256": D.raw_hashes(str(d))}))
    p = lambda n: str(tmp_path / n)
    blob = lambda n: (tmp_path / n / "raw_manifest.json").read_bytes()
    for k, v in (("RESULTS", p("results")), ("EXT_RESULTS", p("ext")), ("REROUTED_RESULTS", p("rerouted")), ("DEEPSWE_RESULTS", p("deepswe")),
                 ("RAW_MANIFEST", p("results") + "/raw_manifest.json"), ("EXT_MANIFEST", p("ext") + "/raw_manifest.json"),
                 ("manifest_at_tag", lambda: blob("results")), ("manifest_at_tag_v2", lambda: blob("ext")), ("manifest_at_tag_v3", blob),
                 ("deepswe_labels", lambda: {c["case_id"]: "yes" for c in CASES})):
        monkeypatch.setattr(D, k, v)
    for route in (None, "old"):
        ds = D.load_real(("bfcl", "deepswe"), extended=True, bfcl_route=route)
        i, j = ds.case_ids.index(b["case_id"]), ds.case_ids.index(s["case_id"])
        assert ds.meta["bfcl_route"] == (route or "new") and len(ds.case_ids) == 115
        for m in ALL:
            assert ds.verdicts[m][i] == ("pass" if m in D.REROUTED_MODELS and route is None else "fail"), (m, route)
            assert ds.verdicts[m][j] == "invalid"
    bf = D.load_real(("bfcl",), extended=True)                      # BFCL alone: the frozen pilot data, unchanged
    assert bf.meta["bfcl_route"] == "old" and all(bf.verdicts[m][bf.case_ids.index(b["case_id"])] == "fail" for m in ALL)
    # s11 2026-12-25: nemotron-3-ultra's OpenRouter verdict is used only by the fill, and only where the primary one is missing
    d, u = tmp_path / "deepswe", D.ULTRA
    openr = {**_rec(u, s, NEW, "pass"), "settings_hash": D.ULTRA_FILL_HASH}
    for primary, want in ((True, "invalid"), (False, "pass")):
        recs = [r for r in files["deepswe"] if primary or r["model"] != u] + [openr]
        (d / "raw.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
        (d / "raw_manifest.json").write_text(json.dumps({"sha256": D.raw_hashes(str(d))}))
        plain = D.load_real(("bfcl", "deepswe"), extended=True)
        fill = D.load_real(("bfcl", "deepswe"), extended=True, ultra_fill=True)
        assert plain.verdicts[u][j] == ("invalid" if primary else None) and plain.meta["ultra_filled"] == []
        assert fill.verdicts[u][j] == want and fill.meta["ultra_filled"] == ([] if primary else [s["case_id"]])
    with pytest.raises(AssertionError):
        D.load_real(("bfcl", "deepswe"), extended=True, ultra_fill=True, replicate=2)
    with pytest.raises(AssertionError):
        D.load_real(("bfcl", "deepswe"))                            # never a mix without the added models


# ---------------------------------------------------------------- report section 7

def test_verdict_agreement():
    assert RP.verdict_agreement(["pass", "fail", None, "fail"], ["pass", "pass", "fail", "fail"]) == (3, pytest.approx(2 / 3), pytest.approx(0.4))
    assert RP.verdict_agreement([None], ["pass"])[0] == 0


def test_section_7_uses_old_route_data_and_leaves_the_rest_unchanged():
    th = {"saturation_min_errors": 5, "p1_refute_point_threshold": 0.05, "p2_max_fraction_of_independent_gain": 0.5,
          "p3_min_margin": 0.10, "n_boot": 0, "seed": 7}
    r1, r2, capped = RP.synthetic_inputs()
    flags = np.zeros(len(r1.case_ids), bool); flags[:2] = True
    for d in (r1, r2):
        d.self_disclosing = flags.copy()
    m = D.REROUTED_MODELS[0]
    flip = {c: ("pass" if v == "fail" else "fail") for c, v in zip(r1.case_ids, r1.verdicts[m])}
    old = (r1.with_substitutions(m, flip), r2)
    got, base = RP.build(r1, r2, th, capped, old_route=old), RP.build(r1, r2, th, capped)
    RP.CI_NOTES.clear()
    head, sec7 = got.split("## 7. Routes")
    assert head == base and "## 7." not in base
    assert sec7.count("Sensitivity (old-route BFCL) — ") >= 12
    rows = [l for l in sec7.splitlines() if l.startswith(f"| {m} | old vs new route")]
    assert len(rows) == 2 and "| 0.000 |" in rows[0] and "| 1.000 | 1.000 |" in rows[1]


# ---------------------------------------------------------------- daily driver

def test_reset_times():
    t = lambda *a: dt.datetime(2026, 12, *a, tzinfo=dt.timezone.utc)
    assert DD.last_reset(t(24, 7, 59)) == t(23, 8) and DD.last_reset(t(24, 8)) == t(24, 8)
    assert DD.next_attempt_after_quota(t(24, 7, 59)) == t(24, 8, 10) and DD.next_attempt_after_quota(t(24, 8, 5)) == t(25, 8, 10)


def test_driver_runs_replicate_1_then_2_and_stops_on_quota(blind):
    cs, m, budget = CASES[:3], "gemini-3.5-flash", [4]

    def adapter(*a):
        if budget[0] == 0:
            raise R.QuotaExhausted("HTTP 429 daily quota")
        budget[0] -= 1
        return _answer(*a)

    def call(cmd, **k):
        rep = int(cmd[cmd.index("--replicate") + 1])
        assert cmd[cmd.index("--benchmark") + 1] == "deepswe" and "--routes" in cmd
        R.run([m], cs, NEW, adapter, DD.raw_path(rep), replicate=rep, **quiet)
    os.makedirs(R.DEEPSWE_DIR)
    assert DD.attempt(m, cs, NEW, call) == "quota"
    assert [DD.left(m, r, cs, NEW) for r in (1, 2)] == [0, 2]
    assert DD.quota_stopped_since(m, DD.last_reset(dt.datetime.now(dt.timezone.utc)))
    budget[0] = 9
    assert DD.attempt(m, cs, NEW, call) == "done" and budget[0] == 7   # only the two missing cases were called
