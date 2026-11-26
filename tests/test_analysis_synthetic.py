"""Analysis code on synthetic data with planted answers (no real data is read)."""
import itertools
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from analysis import core, data as D, prereg as P, synthetic as S  # noqa: E402

GLM = ("glm-5.2", "glm-5.3-flash")
QWEN = ("qwen3.5-397b", "qwen3.8-27b")
TH = {"saturation_min_errors": 5, "n_boot": 400, "seed": 7, "p1_expected_difference": 0.15,
      "p1_refute_point_threshold": 0.05, "p2_max_fraction_of_independent_gain": 0.5, "p3_min_margin": 0.10}


# ---------------------------------------------------------------- primitives

def test_phi_kappa_known_table():
    # 2x2 table: both 20, a only 10, b only 10, neither 60 -> phi = (20*60-10*10)/sqrt(30*70*30*70) = 1100/2100
    x = np.array([1] * 20 + [1] * 10 + [0] * 10 + [0] * 60, float)
    y = np.array([1] * 20 + [0] * 10 + [1] * 10 + [0] * 60, float)
    assert core.phi(x, y) == pytest.approx(1100 / 2100)
    po, pe = 0.8, 0.3 * 0.3 + 0.7 * 0.7
    assert core.kappa(x, y) == pytest.approx((po - pe) / (1 - pe))


def test_phi_undefined_and_nan_handling():
    assert math.isnan(core.phi([0, 0, 0], [1, 0, 1]))            # constant -> undefined
    assert core.phi([1, 0, np.nan, 1], [1, 0, 1, 1]) == pytest.approx(1.0)   # nan case dropped
    c = core.ci([math.nan, 0.1, 0.2, math.nan])
    assert c["share_undefined"] == 0.5 and c["n_defined"] == 2


def test_poisson_binomial_matches_brute_force():
    ps = [0.9, 0.7, 0.6, 0.8, 0.55]
    brute = sum(np.prod([p if s else 1 - p for p, s in zip(ps, bits)])
                for bits in itertools.product([0, 1], repeat=5) if sum(bits) >= 3)
    assert core.poisson_binomial_at_least(ps, 3) == pytest.approx(brute)


def test_cluster_bootstrap_resamples_whole_findings():
    clusters = np.array(["a", "a", "b", "c", "c", "c"])
    rng = np.random.default_rng(0)
    for _ in range(50):
        idx = core.cluster_indices(clusters, rng)
        for f in np.unique(clusters[idx]):     # every drawn finding comes with all its cases, k times
            k = (clusters[idx] == f).sum() / (clusters == f).sum()
            assert k == int(k) and k >= 1


# ---------------------------------------------------------------- planted answer is recovered

def test_planted_phi_recovered_and_others_near_zero():
    ds = S.make(n_findings=500, planted={GLM: {"fail": 0.5}}, seed=1)
    f = ds.subset(ds.labels == "fail")
    assert core.phi(f.errors(*GLM[:1]), f.errors(GLM[1])) == pytest.approx(0.5, abs=0.05)
    for a, b in itertools.combinations(S.MAJORITY, 2):
        assert abs(core.phi(f.errors(a), f.errors(b))) < 0.07, (a, b)
    null = core.shuffled_null(f.errors(GLM[0]), f.errors(GLM[1]), 300, 0)
    assert abs(null["mean"]) < 0.02 and null["lo"] < 0 < null["hi"]


def test_findings_ci_covers_planted_value():
    """Coverage of the findings-level 95% CI over repeated synthetic datasets, at a size where the
    percentile bootstrap should be near nominal (150 findings). At the real BFCL size it is not:
    see analysis/coverage_study.py and results/analysis_coverage_synthetic.json (about 80-87%)."""
    reps, cover_planted, cover_zero = 100, 0, 0
    for s in range(reps):
        ds = S.make(n_findings=150, planted={GLM: {"fail": 0.5}}, seed=100 + s)
        r = P.pair_result(ds, *GLM, "fail", {**TH, "n_boot": 300, "seed": s}, null=False)
        cover_planted += r["ci_findings"]["lo"] <= 0.5 <= r["ci_findings"]["hi"]
        r0 = P.pair_result(ds, *QWEN, "fail", {**TH, "n_boot": 300, "seed": s}, null=False)
        cover_zero += r0["ci_findings"]["lo"] <= 0.0 <= r0["ci_findings"]["hi"]
    assert 0.89 <= cover_planted / reps <= 0.995, cover_planted / reps
    assert 0.89 <= cover_zero / reps <= 0.995, cover_zero / reps


def test_cluster_ci_wider_than_case_ci_when_findings_are_clustered():
    """With errors shared inside findings, the findings-level CI must widen versus the case-level CI."""
    ds = S.make(n_findings=30, cases_per_finding=6, planted={GLM: {"fail": 0.5}}, seed=5)
    for m in ds.verdicts:      # within each finding and class, copy the first case's verdict to the rest
        v = ds.verdicts[m]
        for f in np.unique(ds.findings):
            for cls in ("fail", "pass"):
                idx = np.flatnonzero((ds.findings == f) & (ds.labels == cls))
                if len(idx):
                    v[idx] = v[idx[0]]
    r = P.pair_result(ds, *GLM, "fail", {**TH, "n_boot": 800}, null=False)
    wf = r["ci_findings"]["hi"] - r["ci_findings"]["lo"]
    wc = r["ci_cases"]["hi"] - r["ci_cases"]["lo"]
    assert wf > wc * 1.2, (wf, wc)


# ---------------------------------------------------------------- P1 decisions

def test_p1_supported_when_both_same_family_pairs_correlated():
    ds = S.make(n_findings=150, planted={GLM: {"fail": 0.5}, QWEN: {"fail": 0.5}}, seed=2)
    r = P.p1(ds, S.SAME_PAIRS, S.MAJORITY, TH)
    assert r["decision"] == "supported", r["decision_reason"]
    assert r["difference"] == pytest.approx(0.5, abs=0.1)
    assert r["ci_findings"]["lo"] <= 0.5 <= r["ci_findings"]["hi"]


def test_p1_refuted_when_all_errors_independent():
    ds = S.make(n_findings=300, seed=3)
    r = P.p1(ds, S.SAME_PAIRS, S.MAJORITY, TH)
    assert r["decision"] == "refuted", (r["difference"], r["ci_findings"], r["decision_reason"])


def test_p1_one_correlated_pair_is_partially_supported():
    ds = S.make(n_findings=150, planted={GLM: {"fail": 0.5}}, seed=4)
    r = P.p1(ds, S.SAME_PAIRS, S.MAJORITY, TH)
    assert r["decision"] == "partially supported", (r["decision"], r["decision_reason"])


def test_p1_pilot_issues_no_verdict():
    ds = S.make(n_findings=150, planted={GLM: {"fail": 0.5}, QWEN: {"fail": 0.5}}, seed=2)
    r = P.p1(ds, S.SAME_PAIRS, S.MAJORITY, {**TH, "pilot_no_verdicts": True}, pilot=True)
    assert r["decision"] == "no verdict (descriptive pilot)" and "ci_findings" in r


def test_p1_cross_mean_excludes_pairs_failing_saturation_and_reports_inclusive():
    rates = {"deepseek-v4-flash": {"fail": 0.02, "pass": 0.2}}     # deepseek has < 5 FAIL errors
    ds = S.make(n_findings=60, rates=rates, planted={GLM: {"fail": 0.5}, QWEN: {"fail": 0.5}}, seed=21)
    r = P.p1(ds, S.SAME_PAIRS, S.MAJORITY, TH)
    failing = {tuple(p) for p in r["cross_failing_saturation"]}
    assert failing and all("deepseek-v4-flash" in p for p in failing)
    kept = [c["phi"] for c in r["cross_pairs"] if tuple(c["pair"]) not in failing and math.isfinite(c["phi"])]
    assert r["mean_cross"] == pytest.approx(np.mean(kept)) and r["n_cross_defined"] == len(kept)
    assert math.isfinite(r["difference_inclusive"]) and "ci_findings_inclusive" in r


def test_saturation_rule_triggers_with_too_few_errors():
    rates = {"qwen3.8-27b": {"fail": 0.03, "pass": 0.2}}       # ~3 FAIL errors in ~90 FAIL cases
    ds = S.make(n_findings=50, rates=rates, planted={GLM: {"fail": 0.5}}, seed=6)
    r = P.p1(ds, S.SAME_PAIRS, S.MAJORITY, TH)
    q = [s for s in r["same_pairs"] if s["pair"] == list(QWEN)][0]
    assert q["errors_b"] < 5 and q["saturation_ok"] is False
    assert r["decision"] == "inconclusive" and "saturation" in r["decision_reason"]


def test_unset_thresholds_are_reported_not_guessed():
    ds = S.make(n_findings=40, planted={GLM: {"fail": 0.5}, QWEN: {"fail": 0.5}}, seed=8)
    unset = {k: None for k in TH}; unset["seed"] = 1
    r = P.p1(ds, S.SAME_PAIRS, S.MAJORITY, unset)
    assert r["decision"] == "threshold not set" and "ci_findings" not in r
    assert P.p2(ds, S.MAJORITY, unset)["prediction_holds"] is None
    assert P.p3(ds, S.MAJORITY, unset)["prediction_holds"] is None


# ---------------------------------------------------------------- invalid handling

def test_invalid_counts_as_error_or_is_excluded():
    ds = S.make(n_findings=60, invalid_share=0.5, seed=9)
    m = "deepseek-v4-flash"
    inv = np.array([x == "invalid" for x in ds.verdicts[m]])
    assert inv.sum() > 0
    assert (ds.errors(m, "error")[inv] == 1).all()
    assert np.isnan(ds.errors(m, "exclude")[inv]).all()
    r = P.pair_result(ds, m, "glm-5.2", "fail", {**TH, "n_boot": 0}, invalid="exclude")
    inv_g = np.array([x == "invalid" for x in ds.verdicts["glm-5.2"]])
    assert r["n_cases"] == int((~inv & ~inv_g & (ds.labels == "fail")).sum())


def test_shared_invalids_inflate_phi_under_primary_but_not_exclude():
    """The PREREG section 11 concern: shared cap-outs (invalid on the same cases) raise phi when
    invalid = error; excluding invalids removes it."""
    ds = S.make(n_findings=200, seed=10)
    f = ds.labels == "fail"
    shared = np.flatnonzero(f)[:40]
    for m in GLM:
        ds.verdicts[m][shared] = "invalid"
    fd = ds.subset(f)
    primary = core.phi(fd.errors(GLM[0]), fd.errors(GLM[1]))
    excluded = core.phi(fd.errors(GLM[0], "exclude"), fd.errors(GLM[1], "exclude"))
    assert primary > 0.15 and abs(excluded) < 0.12 and primary - excluded > 0.1, (primary, excluded)


# ---------------------------------------------------------------- P2, P3

def test_p2_independent_errors_match_independence_prediction():
    ds = S.make(n_findings=300, seed=11)
    r = P.p2(ds, S.MAJORITY, TH)
    assert r["observed_gain"] == pytest.approx(r["independent_gain"], abs=0.04)
    assert r["decision"] == "refuted"


def test_p2_shared_errors_shrink_majority_gain():
    ds = S.make(n_findings=300, seed=12)
    base = ds.errors("glm-5.2") == 1                 # every majority model errs on glm-5.2's error cases
    for m in S.MAJORITY[1:]:
        v = ds.verdicts[m]
        v[base] = np.where(ds.labels[base] == "fail", "pass", "fail")
        v[~base] = ds.labels[~base]
    r = P.p2(ds, S.MAJORITY, TH)
    assert r["observed_gain"] == pytest.approx(0.0, abs=0.01)
    assert r["prediction_holds"] is True and r["decision"] == "supported"


def test_p2_exclude_invalid_drops_ties():
    ds = S.make(n_findings=60, invalid_share=0.6, seed=22)
    r = P.p2(ds, S.MAJORITY, TH, invalid="exclude")
    assert r["invalid"] == "exclude" and r["n_majority_ties_dropped"] > 0
    assert math.isfinite(r["majority_ba"])


def test_p3_recovers_planted_margin():
    rates = {m: {"fail": 0.3, "pass": 0.2} for m in S.MODELS}
    rates["glm-5.2"] = {"fail": 0.1, "pass": 0.2}
    ds = S.make(n_findings=400, rates=rates, seed=13)
    r = P.p3(ds, S.MAJORITY, TH)
    assert r["margin"] == pytest.approx(0.2, abs=0.05) and r["prediction_holds"] is True
    cover = 0
    for s in range(60):                        # CI coverage of the planted margin over datasets
        d = S.make(n_findings=100, rates=rates, seed=500 + s)
        c = P.p3(d, S.MAJORITY, {**TH, "n_boot": 300, "seed": s})["ci_findings"]
        cover += c["lo"] <= 0.2 <= c["hi"]
    assert cover / 60 >= 0.85, cover / 60


# ---------------------------------------------------------------- loader and guard

def test_verdicts_from_records_filters_hash_settings_replicate_status():
    recs = [
        {"model": "m", "case_id": "c1", "prompt_hash": "h1", "settings_hash": "s", "status": "ok", "parsed": "pass"},
        {"model": "m", "case_id": "c2", "prompt_hash": "OLD", "settings_hash": "s", "status": "ok", "parsed": "pass"},
        {"model": "m", "case_id": "c3", "prompt_hash": "h3", "settings_hash": "OTHER", "status": "ok", "parsed": "fail"},
        {"model": "m", "case_id": "c4", "prompt_hash": "h4", "settings_hash": "s", "status": "ok", "parsed": "fail", "replicate": 2},
        {"model": "m", "case_id": "c5", "prompt_hash": "h5", "settings_hash": "s", "status": "error", "parsed": None},
        {"model": "m", "case_id": "c5", "prompt_hash": "h5", "settings_hash": "s", "status": "ok", "parsed": "invalid"},
    ]
    ids = ["c1", "c2", "c3", "c4", "c5"]
    v = D.verdicts_from_records(recs, ["m"], ids, {c: "h" + c[1] for c in ids}, {"m": "s"}, replicate=1)["m"]
    assert list(v) == ["pass", None, None, None, "invalid"]
    v2 = D.verdicts_from_records(recs, ["m"], ids, {c: "h" + c[1] for c in ids}, {"m": "s"}, replicate=2)["m"]
    assert list(v2) == [None, None, None, "fail", None]


def test_real_data_refused_without_approval(monkeypatch, tmp_path):
    monkeypatch.setattr(D, "APPROVAL", str(tmp_path / "nope"))
    with pytest.raises(PermissionError):
        D.load_real()


def test_report_order_and_no_accuracy_before_section_2():
    from analysis import report as RP
    r1, r2, capped = RP.synthetic_inputs()
    th = {**TH, "n_boot": 50}
    text = RP.build(r1, r2, th, capped)
    heads = [text.index(f"## {i}.") for i in range(1, 6)]
    assert heads == sorted(heads)
    before = text[:heads[1]]
    for word in ("accuracy", "recall", "Always-FAIL", "| phi |", "decision:"):
        assert word.lower() not in before.split("## 1. Completion")[1].lower(), word
    assert "pilot" in text.lower() and "Exploratory" in text[heads[4]:]
    for verdict in ("decision: **supported", "decision: **refuted", "decision: **partially", "Prediction holds: True",
                    "Prediction holds: False", "decision: refuted", "decision: supported"):
        assert verdict not in text, verdict                     # pilot: no verdicts anywhere


def test_p1_not_supported_when_neither_pair_beats_median():
    r = {"same_pairs": [{"saturation_ok": True, "phi": 0.10}, {"saturation_ok": True, "phi": 0.12}],
         "difference": 0.2, "median_cross": 0.3, "ci_findings": {"lo": 0.05, "hi": 0.4}}
    assert P.p1_decision(r, TH)[0] == "not supported"


def test_p2_decision_rule():
    assert P.p2_decision(0.02, 0.10, 0.06, 0.5) == "supported"      # obs <= half, CI upper < predicted
    assert P.p2_decision(0.07, 0.10, 0.09, 0.5) == "inconclusive"   # obs > half, CI upper < predicted
    assert P.p2_decision(0.07, 0.10, 0.10, 0.5) == "refuted"        # CI upper reaches predicted
    assert P.p2_decision(0.15, 0.10, 0.20, 0.5) == "refuted"        # CI lies above predicted
    assert P.p2_decision(0.02, 0.10, 0.06, None) == "threshold not set"
