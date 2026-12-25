"""PREREG s11 2026-12-15: the six added models, P1-extended, the 7-model vote, and loading results/extended/ under
data-frozen-v2. Synthetic data and temp files only: no real responses are read."""
import json
import math
import os
import re
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from analysis import core, data as D, prereg as P, report as RP, synthetic as S  # noqa: E402
from auditors.prompt import prompt_hash, render  # noqa: E402
from auditors.run import load_config, select_cases, settings_hash  # noqa: E402

TH = {"saturation_min_errors": 5, "n_boot": 200, "seed": 7, "p1_expected_difference": 0.15,
      "p1_refute_point_threshold": 0.05, "p2_max_fraction_of_independent_gain": 0.5, "p3_min_margin": 0.10,
      "pilot_no_verdicts": True, "bca_if_percentile_coverage_below": 0.92}
ALL = D.ORIGINAL_MODELS + D.EXTENDED_MODELS


def _s11_entry():
    text = open(os.path.join(ROOT, "PREREG.md")).read()
    return next(l for l in text.splitlines() if l.startswith("- **2026-12-15. Added same-family pairs"))


def _pairs(txt):
    return {tuple(x.strip().split(" / ")) for x in txt.split("; ")}


# ---------------------------------------------------------------- the model and pair lists

def test_model_lists_match_config():
    assert ALL == list(load_config()) and len(D.EXTENDED_MODELS) == 6


def test_pair_sets_match_prereg_s11_text():
    """The pairs the code builds are exactly the lists written in the s11 entry (text, not a re-derivation)."""
    entry = open(os.path.join(ROOT, "PREREG.md")).read()
    entry = entry[entry.index("- **2026-12-15. Added same-family pairs"):]
    same_txt = re.search(r"Same-family pairs \(5\): (.*?)\. Excluded", entry).group(1)
    excl_txt = re.search(r"Excluded \(1, stays exploratory\): (.*?)\. Cross-family", entry).group(1)
    cross_txt = re.search(r"Cross-family pairs \(85, [^)]*\): (.*?)\. Statistic", entry).group(1)
    models_txt = re.search(r"Models \(14\): (.*?)\. Pairs: 91\.", entry).group(1)
    same, cross = RP.extended_pair_sets()
    assert models_txt.split(", ") == ALL
    assert set(same) == _pairs(same_txt) and len(same) == 5
    assert set(cross) == _pairs(cross_txt) and len(cross) == 85
    assert _pairs(excl_txt) == {tuple(p) for p in RP.EXCLUDED_PAIRS}
    assert not ({frozenset(p) for p in cross} & {frozenset(p) for p in RP.EXCLUDED_PAIRS})


def test_seven_model_vote_set_matches_s11():
    entry = open(os.path.join(ROOT, "PREREG.md")).read()
    entry = entry[entry.index("- **2026-12-15. Added same-family pairs"):]
    vote = re.search(r"7-model vote = (.*?); same rules", entry).group(1).split(", ")
    assert vote == RP.MAJORITY7 and len(vote) == 7 and RP.MAJORITY7[:5] == RP.MAJORITY


# ---------------------------------------------------------------- decision rules (s11 text, in its order)

def _r(n_int=5, diff=0.3, ci=(0.1, 0.5), above=5, median=0.1):
    same = [{"pair": [f"a{i}", f"b{i}"], "phi": (0.6 if i < above else 0.0), "saturation_ok": True} for i in range(n_int)]
    return {"same_pairs": same, "same_interpretable": [p["pair"] for p in same], "difference": diff,
            "median_cross": median, "ci_findings": {"lo": ci[0], "hi": ci[1]}}


@pytest.mark.parametrize("kw, want", [
    ({}, "supported"),
    ({"above": 3}, "supported"),                       # 3 of 5: strict majority
    ({"n_int": 4, "above": 2}, "partially supported"),  # 2 of 4 is not a strict majority
    ({"above": 2}, "partially supported"),
    ({"above": 0}, "not supported"),
    ({"n_int": 2}, "inconclusive"),                     # fewer than 3 interpretable, even with a large difference
    ({"n_int": 2, "diff": -0.4}, "inconclusive"),       # the <3 rule comes first
    ({"diff": 0.0}, "refuted"), ({"diff": 0.03}, "refuted"),
    ({"ci": (-0.1, 0.5)}, "inconclusive"),
    ({"ci": (math.nan, math.nan)}, "inconclusive"),
])
def test_p1_extended_decision_rules(kw, want):
    assert P.p1_extended_decision(_r(**kw), TH)[0] == want


def test_p1_extended_no_verdict_in_pilot():
    assert P.p1_extended_decision(_r(), TH, pilot=True)[0] == "no verdict (descriptive pilot)"


# ---------------------------------------------------------------- the statistic

def _ds(planted, n_findings=60, seed=3, rates=None):
    return S.make(n_findings=n_findings, cases_per_finding=3, fail_share=1.0, planted=planted, seed=seed,
                  models=ALL, rates=rates)


def test_p1_extended_statistic_matches_manual_and_drops_uninterpretable_pairs():
    same, cross = RP.extended_pair_sets()
    rates = {"nemotron-3-super": {"fail": 0.0, "pass": 0.0}}          # 0 errors: Nemotron pair not interpretable
    ds = _ds({p: {"fail": 0.5} for p in same[:4]}, rates=rates)
    r = P.p1_extended(ds, same, cross, {**TH, "n_boot": 0})
    assert len(r["same_interpretable"]) == 4 and ["nemotron-3-ultra", "nemotron-3-super"] not in r["same_interpretable"]
    E = {m: ds.errors(m) for m in ALL}
    ok = lambda a, b: np.nansum(E[a]) >= 5 and np.nansum(E[b]) >= 5
    sp = [core.phi(E[a], E[b]) for a, b in same if ok(a, b)]
    cp = [core.phi(E[a], E[b]) for a, b in cross if ok(a, b)]
    assert r["n_cross_interpretable"] == len(cp) == 85 - 12                # the 12 cross pairs with nemotron-3-super
    assert r["difference"] == pytest.approx(np.mean(sp) - np.mean([x for x in cp if math.isfinite(x)]))
    assert r["median_cross"] == pytest.approx(float(np.median([x for x in cp if math.isfinite(x)])))


def test_p1_extended_supported_on_planted_data_and_not_otherwise():
    same, cross = RP.extended_pair_sets()
    r = P.p1_extended(_ds({p: {"fail": 0.6} for p in same}, n_findings=80), same, cross, TH)
    assert r["decision"] == "supported" and r["ci_findings"]["lo"] > 0
    r0 = P.p1_extended(_ds({}, n_findings=80, seed=4), same, cross, TH)
    assert r0["decision"] in ("refuted", "inconclusive") and abs(r0["difference"]) < 0.1


def test_ultra_missing_cases_leave_only_its_own_pairs():
    """PREREG s11 2026-12-25: nemotron-3-ultra's missing cases are dropped from its pairs only; another model's from all."""
    same, cross = RP.extended_pair_sets()
    ds = _ds({})
    ds.verdicts["nemotron-3-ultra"][:10] = None
    ds.verdicts["gpt-5.4"][20] = None
    r = P.p1_extended(ds, same, cross, {**TH, "n_boot": 0})
    n = len(ds.case_ids)
    for p in r["same_pairs"] + r["cross_pairs"]:
        a, b = p["pair"]
        keep = np.arange(n) != 20
        if "nemotron-3-ultra" in p["pair"]:
            keep[:10] = False
        assert p["n_cases"] == keep.sum() and p["phi"] == pytest.approx(core.phi(ds.errors(a)[keep], ds.errors(b)[keep]))
    assert r["n_cases"] == n - 1


def test_report_section_8_uses_the_filled_data_and_leaves_the_rest_unchanged():
    th = {**TH, "n_boot": 0}
    full, r2, capped = RP.synthetic_inputs()
    m, ids = "nemotron-3-ultra", full.case_ids[:6]
    r1 = full.with_substitutions(m, {c: None for c in ids})
    fill = full.with_substitutions(m, {ids[5]: None})
    fill.meta["ultra_filled"] = ids[:5]
    got, base = RP.build(r1, r2, th, capped, ultra_fill=fill), RP.build(r1, r2, th, capped)
    RP.CI_NOTES.clear()
    head, sec8 = got.split("## 8. Sensitivity")
    assert head == base and "Run 1 only. 5 DeepSWE cases" in sec8
    assert sec8.count("P1-extended, FAIL class") == 2 and sec8.count("| nemotron-3-ultra / ") >= 13


# ---------------------------------------------------------------- the report

def test_report_runs_p1_extended_and_seven_model_vote(monkeypatch):
    r1, r2, capped = RP.synthetic_inputs()
    calls = []
    real_x, real_p2, real_p3 = P.p1_extended, P.p2, P.p3
    monkeypatch.setattr(P, "p1_extended", lambda ds, s, c, th, invalid="error", **k: calls.append(("x", len(s), len(c), invalid)) or real_x(ds, s, c, th, invalid=invalid, **k))
    monkeypatch.setattr(P, "p2", lambda ds, maj, th, invalid="error": calls.append(("p2", tuple(maj), invalid)) or real_p2(ds, maj, th, invalid))
    monkeypatch.setattr(P, "p3", lambda ds, maj, th, invalid="error": calls.append(("p3", tuple(maj), invalid)) or real_p3(ds, maj, th, invalid=invalid))
    text = RP.build(r1, r2, {**TH, "n_boot": 0}, capped)
    RP.CI_NOTES.clear()
    assert ("x", 5, 85, "error") in calls and ("x", 5, 85, "exclude") in calls
    for fn in ("p2", "p3"):
        for inv in ("error", "exclude"):
            assert (fn, tuple(RP.MAJORITY7), inv) in calls and (fn, tuple(RP.MAJORITY), inv) in calls
    sec3 = text.split("## 3. Pre-registered secondaries")[1].split("## 4.")[0]
    assert sec3.count("**P1-extended (PREREG §11 2026-12-15)") == 2


# ---------------------------------------------------------------- loading results/extended/ (data-frozen-v2)

def _rec(model, case, rep=1, parsed="fail"):
    m = load_config()[model]
    return {"model": model, "case_id": case["case_id"], "prompt_hash": prompt_hash(render(case)),
            "settings_hash": settings_hash(m), "replicate": rep, "status": "ok", "parsed": parsed}


@pytest.fixture
def real_dirs(monkeypatch, tmp_path):
    """Temp results/ and results/extended/ with manifests standing in for their tagged blobs."""
    ok = tmp_path / "APPROVED"; ok.write_text("")
    monkeypatch.setattr(D, "APPROVAL", str(ok))
    res, ext = tmp_path / "results", tmp_path / "results" / "extended"
    ext.mkdir(parents=True)
    c = select_cases("bfcl")[0]
    (res / "raw.jsonl").write_text("\n".join(json.dumps(r) for r in (
        _rec("glm-5.2", c, parsed="fail"), {**_rec("gpt-5.4", c, parsed="pass")})) + "\n")      # gpt-5.4 here: ignored
    (ext / "raw.jsonl").write_text("\n".join(json.dumps(r) for r in (
        _rec("gpt-5.4", c, parsed="fail"), _rec("glm-5.2", c, parsed="pass"))) + "\n")          # glm-5.2 here: ignored
    m1, m2 = tmp_path / "m1.json", tmp_path / "m2.json"
    m1.write_text(json.dumps({"sha256": D.raw_hashes(str(res))}))
    m2.write_text(json.dumps({"sha256": D.raw_hashes(str(ext))}))
    for k, v in (("RESULTS", str(res)), ("RAW_MANIFEST", str(m1)), ("EXT_RESULTS", str(ext)), ("EXT_MANIFEST", str(m2))):
        monkeypatch.setattr(D, k, v)
    monkeypatch.setattr(D, "manifest_at_tag", lambda: m1.read_bytes())
    return c, m2


def test_extended_load_refused_when_v2_is_not_pinned(real_dirs, monkeypatch):
    monkeypatch.setattr(D, "FROZEN2_COMMIT", None)
    with pytest.raises(PermissionError, match="not frozen yet"):
        D.load_real(("bfcl",), extended=True)


def test_committed_ext_manifest_equals_blob_at_data_frozen_v2():
    """The committed results/extended/raw_manifest.json is byte-identical to its blob at data-frozen-v2 (4955e9d),
    read through the pinned commit and hash. Reads the manifest only, no raw file."""
    import hashlib
    import subprocess
    assert D.FROZEN2_COMMIT == "4955e9d7bc93e818de11008b465fe8161f3210f4"
    assert subprocess.run(["git", "-C", ROOT, "rev-parse", "refs/tags/data-frozen-v2^{commit}"], capture_output=True,
                          text=True).stdout.strip() == D.FROZEN2_COMMIT
    blob = D.manifest_at_tag_v2()
    assert blob == open(D.EXT_MANIFEST, "rb").read()
    assert hashlib.sha256(blob).hexdigest() == D.FROZEN2_MANIFEST_SHA256
    assert sorted(json.loads(blob)["sha256"]) == ["raw.jsonl", "raw_rep2.jsonl"]


def test_v2_pin_mismatch_refused(monkeypatch):
    monkeypatch.setattr(D, "FROZEN2_MANIFEST_SHA256", "0" * 64)
    with pytest.raises(PermissionError):
        D.manifest_at_tag_v2()


def test_each_file_is_read_only_for_its_own_models(real_dirs, monkeypatch):
    c, m2 = real_dirs
    monkeypatch.setattr(D, "manifest_at_tag_v2", lambda: m2.read_bytes())
    ds = D.load_real(("bfcl",), extended=True)
    i = ds.case_ids.index(c["case_id"])
    assert ds.verdicts["glm-5.2"][i] == "fail" and ds.verdicts["gpt-5.4"][i] == "fail"
    assert set(ds.verdicts) == set(ALL)
    base = D.load_real(("bfcl",))                                            # without extended: originals only
    assert set(base.verdicts) == set(D.ORIGINAL_MODELS)
    with pytest.raises(AssertionError):
        D.load_real(("bfcl",), models=["gpt-5.4"])                           # never from the frozen file


def test_extended_manifest_mismatch_refused(real_dirs, monkeypatch):
    c, m2 = real_dirs
    monkeypatch.setattr(D, "manifest_at_tag_v2", lambda: b'{"sha256": {}}')
    with pytest.raises(PermissionError, match="differs from its blob at tag data-frozen-v2"):
        D.load_real(("bfcl",), extended=True)


# ---------------------------------------------------------------- PREREG s11 2026-12-17: pair labels in every table

def test_every_table_pair_type_comes_from_the_p1_extended_family_map():
    """Every table row '| a / b | type |' in the report labels the pair as extended_pair_sets() does: same-family
    -> 'same', the excluded gemini/gemma pair -> 'gemini/gemma', every other pair -> 'cross'. The three added
    same-family pairs were labelled 'cross' in the exploratory tables of the v1 pilot report."""
    r1, r2, capped = RP.synthetic_inputs()
    text = RP.build(r1, r2, {**TH, "n_boot": 0}, capped)
    RP.CI_NOTES.clear()
    same, cross = RP.extended_pair_sets()
    want = {**{frozenset(p): "same" for p in same}, **{frozenset(p): "cross" for p in cross},
            **{frozenset(p): "gemini/gemma" for p in RP.EXCLUDED_PAIRS}}
    rows = re.findall(r"^\| ([\w.\-]+) / ([\w.\-]+) \| (same|cross|gemini/gemma) \|", text, re.M)
    assert len(rows) >= 2 * 91                                       # pooled + every-pair tables at least
    bad = [(a, b, k) for a, b, k in rows if want[frozenset((a, b))] != k]
    assert not bad, bad
    for a, b in same[2:]:                                            # the s11 2026-12-15 pairs appear as 'same'
        assert (a, b, "same") in rows
    ceiling = text.split("Same-family phi relative to the retest ceiling")[1].split("**")[0]
    for a, b in same + RP.EXCLUDED_PAIRS:
        assert f"- {a} / {b}: phi" in ceiling


# ---------------------------------------------------------------- PREREG s11 2026-12-17: coverage label per CI design

def test_fci_sim_label_only_on_phi_at_the_simulated_design(monkeypatch):
    monkeypatch.setattr(RP, "CI_NOTES", {"phi": "SIMLABEL", "design": (19, 11)})
    c = {"lo": 0.1, "hi": 0.5, "share_undefined": 0.0}
    assert RP.fci(c, "phi", 19, 11).endswith("[SIMLABEL]")
    assert RP.fci(c, "phi", 16, 10).endswith("[coverage not simulated for this design (16 cases, 10 findings)]")
    assert RP.fci(c, "phi", 23, 12).endswith("[coverage not simulated for this design (23 cases, 12 findings)]")
    assert RP.fci(c, "other", 19, 11).endswith("[coverage not simulated for this design (19 cases, 11 findings)]")
    with pytest.raises(ValueError):
        RP.fci(c, "phi")


def test_report_sim_label_only_on_rows_with_the_simulated_design(monkeypatch):
    """Built on synthetic data with the simulated design set to the synthetic FAIL class: the label appears only
    in findings-CI cells of pair rows on that design; every other CI names its own design."""
    r1, r2, capped = RP.synthetic_inputs()
    a = r1.subset(r1.answerable & (r1.labels == "fail"))
    design = (len(a.case_ids), len(np.unique(a.findings)))
    monkeypatch.setattr(RP, "pilot_ci_notes", lambda method: {"phi": "SIMLABEL", "design": design})
    text = RP.build(r1, r2, {**TH, "n_boot": 20}, capped)
    RP.CI_NOTES.clear()
    assert "coverage not simulated for this statistic" not in text
    assert text.count("[SIMLABEL]") > 0
    rows = re.findall(r"^\| [\w.\-]+ / [\w.\-]+ \| (?:same|cross|gemini/gemma|fail|pass) \| (\d+) \| [^|]*\| [^|]*\| [^|]*\| ([^|]*)\|",
                      text, re.M)
    assert rows
    for n, cell in rows:
        if "SIMLABEL" in cell:
            assert int(n) == design[0], (n, cell)
        else:
            assert f"coverage not simulated for this design ({n} cases, " in cell, (n, cell)
    for line in text.splitlines():                                   # any CI outside a pair row
        if "SIMLABEL" in line:
            assert line.startswith("| "), line


def test_no_deepswe_loaded_p2_inclusive_block_is_one_line():
    r1, r2, capped = RP.synthetic_inputs()
    assert not (r1.benchmark == "deepswe").any()
    text = RP.build(r1, r2, {**TH, "n_boot": 0}, capped)
    RP.CI_NOTES.clear()
    sec5 = text.split("## 5. Exploratory")[1]
    hits = [l for l in sec5.splitlines() if "P2 with DeepSWE PASS cases included" in l]
    assert hits == ["**Exploratory — P2 with DeepSWE PASS cases included (PREREG §11 2026-11-27)**: identical to the "
                    "BFCL-only P2: no DeepSWE data loaded."]
    assert "PASS side BFCL + DeepSWE" not in text
