"""PREREG s11 2026-12-19: exploratory difficulty-adjusted co-error analysis. Synthetic data only."""
import math
import os
import re
import sys

import numpy as np
import pytest
from scipy.integrate import quad
from scipy.special import expit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from analysis import core, difficulty as DF, report as RP, synthetic as S  # noqa: E402
from analysis.data import Dataset  # noqa: E402

TH = {"saturation_min_errors": 5, "n_boot": 0, "seed": 7, "p1_expected_difference": 0.15,
      "p1_refute_point_threshold": 0.05, "p2_max_fraction_of_independent_gain": 0.5, "p3_min_margin": 0.10,
      "pilot_no_verdicts": True, "bca_if_percentile_coverage_below": 0.92}
FAM = RP.model_families()
SAME, CROSS = RP.extended_pair_sets()
MODELS = list(FAM)


def test_spec_matches_prereg_s11():
    entry = open(os.path.join(ROOT, "PREREG.md")).read()
    entry = entry[entry.index("- **2026-12-19. Exploratory difficulty-adjusted"):]
    assert "Strata, fixed now: 0, 1, 2–3, 4–6, 7–12." in entry
    assert [DF.stratum_label(*s) for s in DF.STRATA] == ["0", "1", "2–3", "4–6", "7–12"]
    assert "40-point Gauss–Hermite" in entry and DF.GH_NODES == 40
    assert "2,000 resamples" in entry and DF.N_BOOT == 2000
    assert len(SAME) == 5 and len(CROSS) == 85 and len(MODELS) == 14


def test_strata_cover_0_to_12_once_each():
    assert [DF.stratum_of(d) for d in range(13)] == [0, 1, 2, 2, 3, 3, 3, 4, 4, 4, 4, 4, 4]
    with pytest.raises(ValueError):
        DF.stratum_of(13)


def _tiny():
    """3 cases; errors set by hand."""
    err = {m: [0, 0, 0] for m in MODELS}
    err["gpt-5.4"] = [1, 1, 0]; err["gpt-5.4-mini"] = [1, 0, 0]
    for m in MODELS[:5]:
        err[m][0] = 1                                                   # 5 more models err on case 0
    v = {m: np.array(["pass" if e else "fail" for e in err[m]], object) for m in MODELS}
    return Dataset(["c0", "c1", "c2"], np.array(["fail"] * 3), np.array(["f0", "f1", "f1"]), np.ones(3, bool),
                   np.array(["bfcl"] * 3), v), err


def test_difficulty_counts_the_other_models_only():
    ds, err = _tiny()
    _, _, rows = DF.co_error_table(ds, SAME, CROSS, MODELS)
    total = np.sum([err[m] for m in MODELS], axis=0)                       # [7, 1, 0]
    k = SAME.index(("gpt-5.4", "gpt-5.4-mini"))
    sel = slice(3 * k, 3 * k + 3)
    assert list(rows["co"][sel]) == [1, 0, 0]
    assert list(rows["difficulty"][sel]) == [5, 0, 0] == list(total - np.array(err["gpt-5.4"]) - np.array(err["gpt-5.4-mini"]))
    assert len(rows["co"]) == 3 * 90 and rows["same"].sum() == 3 * 5


def test_population_is_answerable_fail_cases_every_model_answered():
    ds = S.make_difficulty(FAM, n_findings=10, seed=1)
    ds.labels[0] = "pass"; ds.answerable[1] = False; ds.verdicts["glm-5.2"][2] = None
    _, ids, _ = DF.co_error_table(ds, SAME, CROSS, MODELS)
    assert ids == ds.case_ids[3:]


@pytest.mark.parametrize("s", [0.01, 0.3, 1.3, 3.0])
def test_quadrature_matches_numerical_integration(s):
    """Adaptive quadrature equals the integral computed by scipy.integrate.quad, including sharply peaked cases
    (85 cross-family rows) where plain Gauss-Hermite at fixed nodes is off by ~0.1 in log-likelihood."""
    C = np.array([[5, 2, 85, 10], [5, 0, 85, 1], [5, 5, 85, 60], [5, 2, 85, 68], [5, 0, 85, 0], [5, 5, 85, 85]], float)
    b0, b1 = -1.2, 0.7
    exact = 0.0
    for ns, ks, nx, kx in C:
        g = lambda u: (math.exp(ks * (b0 + b1 + u) - ns * np.logaddexp(0, b0 + b1 + u) + kx * (b0 + u)
                                - nx * np.logaddexp(0, b0 + u)) * math.exp(-u * u / (2 * s * s)) / (s * math.sqrt(2 * math.pi)))
        exact += math.log(quad(g, -12 * s, 12 * s, limit=400, epsabs=0, epsrel=1e-11, points=[0])[0])
    assert DF._negloglik([b0, b1, math.log(s)], DF.counts_design(C)) == pytest.approx(-exact, rel=1e-8)


def test_mode_search_converges_where_plain_newton_oscillates():
    """From u = 0, undamped Newton ended at u = -45 for counts [5, 2, 85, 68] (b0 -2, s 1.5); the safeguarded
    search finds the root of the derivative for every case, extreme counts included."""
    C = np.array([[5, 2, 85, 68], [5, 0, 85, 0], [5, 5, 85, 85], [5, 1, 85, 3]], float)
    D = DF.counts_design(C)
    for b0, b1, s in ((-2.0, 0.0, 1.5), (-2.0, 1.0, 20.0), (3.0, -2.0, 0.01)):
        m = DF._mode(D, [b0, b1], s * s)
        _, g, _ = D.loglik([b0, b1], m)
        d = g - m / (s * s)
        assert np.all(np.abs(d) < 1e-6 * (1 + np.abs(m) / (s * s)))           # root of the derivative, relative
    assert DF._mode(D, [-2.0, 0.0], 2.25)[0, 0] > 0                       # 68 of 85 co-errors: a hard case


def _glmm_counts(b0, b1, s, n_cases, seed, ns=5, nx=85):
    rng = np.random.default_rng(seed)
    u = rng.normal(0, s, n_cases)
    return np.column_stack([np.full(n_cases, ns), rng.binomial(ns, expit(b0 + b1 + u)),
                            np.full(n_cases, nx), rng.binomial(nx, expit(b0 + u))]).astype(float)


@pytest.mark.parametrize("b1", [0.0, 1.0])
def test_glmm_recovers_planted_parameters(b1):
    fit = DF.fit_glmm(_glmm_counts(-2.0, b1, 1.5, 1500, seed=3))
    assert fit["converged"]
    assert fit["b1"] == pytest.approx(b1, abs=0.15) and fit["b0"] == pytest.approx(-2.0, abs=0.15)
    assert fit["s"] == pytest.approx(1.5, abs=0.15)


def test_glmm_without_case_effect_equals_pooled_logit_difference():
    C = _glmm_counts(-1.0, 0.5, 0.0, 2000, seed=4)
    ns, ks, nx, kx = C.sum(axis=0)
    fit = DF.fit_glmm(C)
    lo = lambda p: math.log(p / (1 - p))
    assert fit["s"] < 0.1 and fit["b1"] == pytest.approx(lo(ks / ns) - lo(kx / nx), abs=0.02)


def test_glmm_undefined_without_co_errors_in_a_group():
    C = np.array([[5, 0, 85, 3], [5, 0, 85, 0]], float)
    assert math.isnan(DF.fit_glmm(C)["b1"])
    C = np.array([[5, 5, 85, 3], [5, 5, 85, 0]], float)                   # every same-family row co-errs
    assert math.isnan(DF.fit_glmm(C)["b1"])


def test_mh_risk_difference_matches_manual():
    S_ = np.array([[10, 5, 100, 20], [0, 0, 50, 5], [20, 2, 40, 2], [4, 4, 0, 0], [0, 0, 0, 0]], float)
    w1, w3 = 10 * 100 / 110, 20 * 40 / 60
    want = (w1 * (0.5 - 0.2) + w3 * (0.1 - 0.05)) / (w1 + w3)            # strata 2 and 4 lack one kind of row
    assert DF.mh_risk_difference(S_) == pytest.approx(want)
    assert math.isnan(DF.mh_risk_difference(np.zeros((5, 4))))


def test_difficulty_only_data_inflates_phi_but_not_the_adjusted_estimates():
    """Shared case difficulty and no family effect: every pair's phi is positive, but b1 and the stratified
    difference are near 0 with CIs covering 0."""
    ds = S.make_difficulty(FAM, n_findings=100, case_sd=2.0, family_sd=0.0, seed=11)
    E = {m: ds.errors(m) for m in MODELS}
    assert np.mean([core.phi(E[a], E[b]) for a, b in CROSS]) > 0.2
    r = DF.difficulty_adjusted(ds, SAME, CROSS, MODELS, TH, n_boot=60)
    assert abs(r["glmm"]["b1"]) < 0.3 and r["ci_b1"]["lo"] < 0 < r["ci_b1"]["hi"]
    assert abs(r["mh_difference"]) < 0.05 and r["ci_mh_difference"]["lo"] < 0 < r["ci_mh_difference"]["hi"]


def test_planted_family_effect_is_detected():
    ds = S.make_difficulty(FAM, n_findings=100, case_sd=2.0, family_sd=1.5, seed=12)
    r = DF.difficulty_adjusted(ds, SAME, CROSS, MODELS, TH, n_boot=60)
    assert r["glmm"]["b1"] > 0.3 and r["ci_b1"]["lo"] > 0
    assert r["mh_difference"] > 0 and r["ci_mh_difference"]["lo"] > 0


def test_bootstrap_resamples_whole_findings():
    ds = S.make_difficulty(FAM, n_findings=30, family_sd=1.0, seed=13)
    a = DF.difficulty_adjusted(ds, SAME, CROSS, MODELS, TH, n_boot=50)
    b = DF.difficulty_adjusted(ds, SAME, CROSS, MODELS, TH, n_boot=50)
    assert a["ci_b1"] == b["ci_b1"]                                      # seeded
    findings, _, rows = DF.co_error_table(ds, SAME, CROSS, MODELS)
    C = DF.case_counts(rows, len(findings))
    vals = core.bootstrap(lambda idx: DF.fit_glmm(C[idx])["b1"], len(findings), findings, 50, TH["seed"], "findings")
    assert core.ci(vals) == a["ci_b1"]


# ---------------------------------------------------------------- the report

def _report(monkeypatch, tmp_path, confirmatory):
    import json
    r1, r2, capped = RP.synthetic_inputs()
    for d in (r1, r2):
        d.benchmark[:] = "bfcl"
        if confirmatory:
            d.benchmark[::2] = "deepswe"
    if confirmatory:
        import collections
        sizes = sorted(collections.Counter(r1.findings[np.asarray(r1.answerable, bool) & (r1.labels == "fail")]).values())
        f = tmp_path / "cov.json"
        f.write_text(json.dumps([{"label": RP.CONFIRMATORY_COVERAGE_LABEL, "method": m, "planted_phi": p, "reps": 200,
                                  "cluster_sizes": sizes, "coverage": 0.94} for m in ("percentile", "bca") for p in (0.5, 0.0)]))
        monkeypatch.setattr(RP, "COVERAGE_FILE", str(f))
    monkeypatch.setattr(DF, "N_BOOT", 20)
    text = RP.build(r1, r2, {**TH, "n_boot": 30}, capped, pilot=not confirmatory)
    RP.CI_NOTES.clear()
    return text


def test_section_only_at_the_confirmatory_stage(monkeypatch, tmp_path):
    assert "difficulty-adjusted" not in _report(monkeypatch, tmp_path, confirmatory=False)
    text = _report(monkeypatch, tmp_path, confirmatory=True)
    sec5 = text.split("## 5. Exploratory")[1]
    assert sec5.count("**Exploratory — difficulty-adjusted co-error (PREREG §11 2026-12-19; no verdict)") == 1
    assert "difficulty-adjusted" not in text.split("## 5. Exploratory")[0]
    assert re.search(r"\(a\) Mixed-effects logistic regression .* b1 \(log odds ratio", sec5)
    assert len(re.findall(r"^\| (0|1|2–3|4–6|7–12) \| \d+ \|", sec5, re.M)) == 5
    assert re.search(r"b1 \(log odds ratio[^\n]*findings-level 95% CI \[", sec5)       # CIs with the s11 resamples
    assert re.search(r"\(a, rate-adjusted, secondary; PREREG §11 2026-12-19 and 2026-12-20\)[^\n]*b1 = [-\d.]+ [^\n]*CI \[", sec5)
    assert re.search(r"\(b, rate-adjusted, headline; PREREG §11 2026-12-19 and 2026-12-20\)[^\n]*Mantel–Haenszel[^\n]*CI \[", sec5)
    assert re.search(r"^\| (0|1|2–3|4–6|7–12) \| (<0.005|[\d.]+–[\d.]+|≥0.32) \| \d+ \|", sec5, re.M)


def test_section_resamples_use_the_s11_count_and_none_when_n_boot_is_0(monkeypatch):
    calls = []
    monkeypatch.setattr(DF, "difficulty_adjusted", lambda *a, n_boot, **k: calls.append(n_boot) or {})
    for nb in (10000, 30, 0):
        try:
            RP.difficulty_lines(S.make_difficulty(FAM, n_findings=3), {**TH, "n_boot": nb})
        except (KeyError, TypeError):
            pass
    assert calls == [2000, 2000, 0]


# ---------------------------------------------------------------- rate adjustment (PREREG s11 2026-12-19, rate adjustment)

def _rate_entry():
    entry = open(os.path.join(ROOT, "PREREG.md")).read()
    return entry[entry.index("- **2026-12-19. Rate adjustment"):]


def test_rate_spec_matches_prereg_s11():
    e = _rate_entry()
    assert ("[0, 0.005), [0.005, 0.01), [0.01, 0.02), [0.02, 0.04), [0.04, 0.08), [0.08, 0.16), [0.16, 0.32), [0.32, 1]"
            in e)
    assert DF.EXPECTED_BINS == [(0, .005), (.005, .01), (.01, .02), (.02, .04), (.04, .08), (.08, .16), (.16, .32), (.32, 1)]
    later = open(os.path.join(ROOT, "PREREG.md")).read()
    assert "logit((k_m + 0.5) / (n + 1))" in later and DF.RATE_CONTINUITY == 0.5
    assert [DF.expected_of(x) for x in (0, .0049, .005, .3199, .32, 1.0)] == [0, 0, 1, 6, 7, 7]
    with pytest.raises(ValueError):
        DF.expected_of(1.01)


def test_model_rates_by_hand_on_all_analysed_cases():
    e = np.array([1.0, 0, 0, 1, 0])                           # k = 2, n = 5
    raw, lg = DF.model_rates(e)
    assert list(raw) == [0.4] * 5                             # the same on every case: the case's own outcome included
    assert np.allclose(lg, math.log(2.5 / 6 / (1 - 2.5 / 6)))
    assert np.isfinite(DF.model_rates(np.zeros(4))[1]).all()     # no errors: finite with the correction


def test_rate_covariates_of_a_pair_do_not_depend_on_the_rows_outcome():
    """PREREG s11 2026-12-20: a pair's covariates and expected co-error are the same on every case, so a row's
    expected-co-error bin cannot depend on its own outcome (leave-this-case-out rates did)."""
    ds, err = _tiny()
    _, _, rows = DF.co_error_table(ds, SAME, CROSS, MODELS)
    k = SAME.index(("gpt-5.4", "gpt-5.4-mini"))
    sel = slice(3 * k, 3 * k + 3)
    ra, la = DF.model_rates(np.array(err["gpt-5.4"], float))           # errors [1, 1, 0]
    rb, lb = DF.model_rates(np.array(err["gpt-5.4-mini"], float))      # errors [1, 0, 0]
    assert list(rows["co"][sel]) == [1, 0, 0]
    assert np.allclose(rows["expected"][sel], 2 / 3 * 1 / 3)
    assert np.allclose(rows["x_hi"][sel], np.maximum(la, lb)) and np.allclose(rows["x_lo"][sel], np.minimum(la, lb))
    assert len(set(rows["expected"][sel])) == 1 and len(set(rows["x_hi"][sel])) == 1


def test_analytic_gradient_matches_finite_differences():
    from scipy.optimize import approx_fprime
    ds = S.make_difficulty(FAM, n_findings=15, model_offsets={"glm-5.2": 1.0}, seed=5)
    _, ids, rows = DF.co_error_table(ds, SAME, CROSS, MODELS)
    D = DF.blocks_design(DF.rate_blocks(rows, len(ids)))
    th = np.array([-1.5, 0.3, 0.7, 0.9, 0.2])
    f, g = DF._negloglik(th, D, True)
    assert f == DF._negloglik(th, D)
    assert np.allclose(g, approx_fprime(th, lambda t: DF._negloglik(t, D), 1e-6), rtol=1e-4, atol=1e-3)


def test_rate_adjusted_fit_equals_nelder_mead_optimum():
    ds = S.make_difficulty(FAM, n_findings=25, model_offsets={"glm-5.2": 1.5, "glm-5.3-flash": 1.5}, seed=6)
    _, ids, rows = DF.co_error_table(ds, SAME, CROSS, MODELS)
    D = DF.blocks_design(DF.rate_blocks(rows, len(ids)))
    fit = DF.fit_glmm_rate_adjusted(D)
    beta, s, ll = DF._fit(D, "Nelder-Mead")
    assert fit["converged"] and fit["loglik"] == pytest.approx(ll, abs=1e-5)
    assert [fit[k] for k in ("b0", "b1", "b_hi", "b_lo")] == pytest.approx(list(beta), abs=1e-3)


def test_pooled_rows_give_the_unpooled_likelihood():
    ds = S.make_difficulty(FAM, n_findings=10, seed=8)
    _, ids, rows = DF.co_error_table(ds, SAME, CROSS, MODELS)
    X = np.column_stack([np.ones(len(rows["co"])), rows["same"], rows["x_hi"], rows["x_lo"]])
    D1 = DF.Design(X, np.ones(len(X)), rows["co"], rows["case"], len(ids))
    D2 = DF.blocks_design(DF.rate_blocks(rows, len(ids)))
    assert len(D2.n) < len(D1.n)
    th = [-2.0, 0.4, 0.5, 0.6, 0.1]
    assert DF._negloglik(th, D1) == pytest.approx(DF._negloglik(th, D2), rel=1e-12)


NULL_SIM = dict(n_seeds=20, first_seed=1000, n_findings=80, case_sd=2.0, base=-2.0,
                offsets={"glm-5.2": 2.5, "glm-5.3-flash": 2.5}, n_boot=200)


def null_simulation(n_seeds=NULL_SIM["n_seeds"], first_seed=NULL_SIM["first_seed"]):
    """PREREG s11 2026-12-20: a same-family pair of two high-error models (glm-5.2, glm-5.3-flash at +2.5 on the logit
    scale), shared case difficulty, no family effect; consecutive seeds, none chosen. Per seed: the rate-adjusted MH
    difference with its findings-level percentile CI, and the rate-adjusted mixed model's b1 (point estimate)."""
    out = []
    for seed in range(first_seed, first_seed + n_seeds):
        ds = S.make_difficulty(FAM, n_findings=NULL_SIM["n_findings"], case_sd=NULL_SIM["case_sd"], base=NULL_SIM["base"],
                               model_offsets=NULL_SIM["offsets"], seed=seed)
        findings, ids, rows = DF.co_error_table(ds, SAME, CROSS, MODELS)
        SJ = DF.stratum_counts(rows, len(ids), joint=True)
        mh = DF.mh_risk_difference(SJ.sum(axis=0))
        ci = core.ci(core.bootstrap(lambda idx: DF.mh_risk_difference(SJ[idx].sum(axis=0)), len(ids), findings,
                                    NULL_SIM["n_boot"], TH["seed"], "findings"))
        b1 = DF.fit_glmm_rate_adjusted(DF.blocks_design(DF.rate_blocks(rows, len(ids))))["b1"]
        out.append({"seed": seed, "mh": mh, "lo": ci["lo"], "hi": ci["hi"], "b1": b1})
    return out


@pytest.mark.slow
def test_rate_adjusted_null_simulation_20_seeds():
    """No family effect, 20 consecutive seeds: the headline rate-adjusted MH difference has its CI covering 0 in at
    least 17 and mean |MH| below 0.01; the rate-adjusted mixed model's b1 (secondary) is recorded, and the numbers
    written in PREREG s11 and the report text must be the ones this simulation gives."""
    r = null_simulation()
    covered = sum(x["lo"] < 0 < x["hi"] for x in r)
    assert covered >= 17, covered
    assert np.mean([abs(x["mh"]) for x in r]) < 0.01
    b1 = np.array([x["b1"] for x in r])
    assert np.isfinite(b1).all()
    assert RP.RATE_ADJUSTED_B1_NULL_BIAS == (round(float(b1.mean()), 2), round(float(b1.min()), 2), round(float(b1.max()), 2))
    entry = open(os.path.join(ROOT, "PREREG.md")).read()
    entry = entry[entry.index("- **2026-12-20. Headline of the exploratory difficulty analysis"):]
    assert f"mean |MH| {np.mean([abs(x['mh']) for x in r]):.4f}" in entry
    m, lo, hi = RP.RATE_ADJUSTED_B1_NULL_BIAS
    assert f"mean b1 {m:.2f} (range {lo:.2f} to {hi:.2f})" in entry
    assert f"Rate-adjusted MH: CI covered 0 in {covered} of 20" in entry


def test_null_bias_numbers_appear_next_to_the_mixed_model(monkeypatch, tmp_path):
    m, lo, hi = RP.RATE_ADJUSTED_B1_NULL_BIAS
    sec5 = _report(monkeypatch, tmp_path, confirmatory=True).split("## 5. Exploratory")[1]
    line = [l for l in sec5.splitlines() if l.startswith("(a, rate-adjusted, secondary")][0]
    assert f"mean b1 {m:.2f} (range {lo:.2f} to {hi:.2f})" in line
    head = sec5.index("Headline (PREREG §11 2026-12-20): rate-adjusted Mantel–Haenszel")
    assert head < sec5.index("(a) Mixed-effects") < sec5.index("(a, rate-adjusted")
