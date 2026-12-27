"""PREREG s11 2026-12-27: (a) disattenuated P1 and (b) P1 without the models known not to run at temperature 0.
Synthetic data only."""
import itertools
import json
import math
import os
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from analysis import core, data as D, prereg as P, report as RP, synthetic as S  # noqa: E402

TH = {**json.load(open(os.path.join(ROOT, "analysis", "thresholds.json"))), "n_boot": 0}
ALL = D.ORIGINAL_MODELS + D.EXTENDED_MODELS
CROSS = list(itertools.combinations(RP.MAJORITY, 2))
GEMMA = "gemma-4-31b-it"


def runs(seed=5, n_findings=60, noise=0.1):
    """Run 1 with shared difficulty and a family effect; run 2 = run 1 with a share of the verdicts flipped."""
    a = S.make_difficulty(RP.model_families(), n_findings=n_findings, family_sd=1.0, base=-0.5, seed=seed)
    rng = np.random.default_rng(seed + 100)
    b = a.subset(np.ones(len(a.case_ids), bool))
    for m in b.verdicts:
        flip = rng.random(len(a.case_ids)) < noise
        b.verdicts[m] = np.where(flip, np.where(a.verdicts[m] == "pass", "fail", "pass"), a.verdicts[m]).astype(object)
    return a, b


def set_errors(ds, m, err):
    ds.verdicts[m] = np.where(err, "pass", "fail").astype(object)


def dis(a, b, same=RP.SAME_PAIRS, cross=CROSS, th=TH, **k):
    return P.p1_disattenuated(a, b, same, cross, th, not_estimable=RP.RETEST_NOT_ESTIMABLE, **k)


def test_difference_by_hand():
    a, b = runs()
    r = dis(a, b)
    ret = {m: core.phi(a.errors(m), b.errors(m)) for m in a.verdicts}
    q = lambda x, y: core.phi(a.errors(x), a.errors(y)) / math.sqrt(ret[x] * ret[y])
    assert r["dropped"] == [] and len(r["kept"]["same"]) == 2 and len(r["kept"]["cross"]) == 10
    assert r["difference"] == pytest.approx(np.mean([q(*p) for p in RP.SAME_PAIRS]) - np.mean([q(*p) for p in CROSS]))
    assert r["phi_difference"] == pytest.approx(P.p1(a, RP.SAME_PAIRS, RP.MAJORITY, TH)["difference"])
    assert abs(r["difference"]) > abs(r["phi_difference"])           # ceilings below 1 scale the difference up


def test_perfect_retest_changes_nothing():
    a, _ = runs()
    r = dis(a, a)
    assert r["difference"] == pytest.approx(r["phi_difference"])


@pytest.mark.parametrize("kind", ["negative", "zero", "undefined"])
def test_pair_drops_for_a_retest_that_is_not_positive(kind):
    a, b = runs()
    m, n = "glm-5.2", len(a.case_ids)
    if kind == "negative":
        set_errors(b, m, a.errors(m) == 0)                           # replicate 2 errs exactly where run 1 did not
    elif kind == "zero":
        set_errors(a, m, np.arange(n) % 4 < 2)
        set_errors(b, m, np.arange(n) % 2 == 0)
    else:
        set_errors(b, m, np.zeros(n, bool))                          # no error in replicate 2: phi undefined
    r = dis(a, b)
    ret = r["retest"][m]
    assert {"negative": ret < 0, "zero": abs(ret) < 1e-12 and not ret > 0, "undefined": math.isnan(ret)}[kind]
    want = [("same", ("glm-5.2", "glm-5.3-flash"), "ceiling")] + [("cross", p, "ceiling") for p in CROSS if m in p]
    assert r["dropped"] == want and len(want) == 5
    assert r["kept"]["same"] == [("qwen3.5-397b", "qwen3.8-27b")] and len(r["kept"]["cross"]) == 6
    assert math.isfinite(r["difference"])
    phi = lambda p: core.phi(a.errors(p[0]), a.errors(p[1]))         # the ordinary difference uses the same retained pairs
    assert r["phi_difference"] == pytest.approx(phi(r["kept"]["same"][0]) - np.mean([phi(p) for p in r["kept"]["cross"]]))
    text = "\n".join(RP.disattenuated_lines(r, "T"))
    assert "1 of 2 same-family, 6 of 10 cross-family" in text
    assert "retest phi undefined or not above 0: 1 same-family (glm-5.2 / glm-5.3-flash); 4 cross-family" in text


def test_not_estimable_without_a_same_family_pair():
    a, b = runs()
    for m in ("glm-5.2", "qwen3.5-397b"):
        set_errors(b, m, a.errors(m) == 0)
    r = dis(a, b, th={**TH, "n_boot": 20})
    assert not r["estimable"] and math.isnan(r["difference"]) and "ci_findings" not in r
    assert "**not estimable**" in "\n".join(RP.disattenuated_lines(r, "T"))


def test_gemma_and_saturation_drops_in_p1_extended():
    a, b = runs()
    same, cross = RP.extended_pair_sets()
    r = dis(a, b, same, cross, pairwise=P.PAIRWISE_MODEL)
    assert len(r["dropped"]) == 12 and all(GEMMA in p and w == "marked" and k == "cross" for k, p, w in r["dropped"])
    assert len(r["kept"]["same"]) == 5 and len(r["kept"]["cross"]) == 73
    few = np.zeros(len(a.case_ids), bool)
    few[:3] = True                                                   # 3 errors, below the saturation minimum
    set_errors(a, "muse-spark-1.3", few)
    r = dis(a, b, same, cross, pairwise=P.PAIRWISE_MODEL)
    sat = [p for _, p, w in r["dropped"] if w == "saturation"]
    assert len(sat) == 13 and all("muse-spark-1.3" in p for p in sat)           # with gemma too: saturation comes first
    assert sum(w == "marked" for _, _, w in r["dropped"]) == 11


def test_missing_cases():
    """Unanswered in run 1: dropped for every pair (nemotron-3-ultra: its own pairs only). In replicate 2: only that retest."""
    a, b = runs()
    same, cross = RP.extended_pair_sets()
    n = len(a.case_ids)
    a.verdicts["glm-5.2"][0] = None
    a.verdicts[P.PAIRWISE_MODEL][1:4] = None
    b.verdicts["qwen3.8-27b"][5:9] = None
    r = dis(a, b, same, cross, pairwise=P.PAIRWISE_MODEL)
    assert r["n_cases"] == n - 1
    i = np.arange(1, n)
    j = i[(i < 5) | (i > 8)]
    assert r["retest"]["qwen3.8-27b"] == pytest.approx(core.phi(a.errors("qwen3.8-27b")[j], b.errors("qwen3.8-27b")[j]))
    phi = {p["pair"]: p["phi"] for p in r["pairs"]}
    e = {m: a.errors(m) for m in ALL}
    u = np.arange(4, n)
    assert phi["qwen3.5-397b", "qwen3.8-27b"] == pytest.approx(core.phi(e["qwen3.5-397b"][i], e["qwen3.8-27b"][i]))
    up = next(p for p in phi if P.PAIRWISE_MODEL in p)
    assert phi[up] == pytest.approx(core.phi(e[up[0]][u], e[up[1]][u]))


def test_invalid_treatment_applies_to_phi_and_retest():
    a, b = runs()
    a.verdicts["glm-5.2"][:6] = "invalid"
    b.verdicts["glm-5.2"][3:9] = "invalid"
    for inv in ("error", "exclude"):
        r = dis(a, b, invalid=inv)
        assert r["retest"]["glm-5.2"] == pytest.approx(core.phi(a.errors("glm-5.2", inv), b.errors("glm-5.2", inv)))


def test_bootstrap_recomputes_the_retests_and_is_reproducible():
    a, b = runs(n_findings=25)
    th = {**TH, "n_boot": 40, "ci_method": "percentile"}
    r = dis(a, b, th=th)

    def manual(idx):
        ret = {m: core.phi(a.errors(m)[idx], b.errors(m)[idx]) for m in a.verdicts}
        q = lambda p: (core.phi(a.errors(p[0])[idx], a.errors(p[1])[idx]) / math.sqrt(ret[p[0]] * ret[p[1]])
                       if ret[p[0]] > 0 and ret[p[1]] > 0 else math.nan)
        s, c = [q(p) for p in RP.SAME_PAIRS], [x for x in map(q, CROSS) if math.isfinite(x)]
        return np.mean(s) - np.mean(c) if all(map(math.isfinite, s)) and c else math.nan
    assert r["dropped"] == []
    want = core.ci(core.bootstrap(manual, len(a.case_ids), a.findings, 40, th["seed"]))
    assert (r["ci_findings"]["lo"], r["ci_findings"]["hi"]) == pytest.approx((want["lo"], want["hi"]))
    assert {"ci_cases", "phi_ci_findings", "phi_ci_cases"} <= set(r)


# ---------------------------------------------------------------- (b) and the report

def test_b_removes_exactly_the_pairs_of_the_three_models():
    assert RP.NOT_TEMPERATURE_0 == {"gpt-5.4", "gpt-5.4-mini", "gemini-3.5-flash"}
    same, cross = RP.extended_pair_sets()
    gone = lambda x: {frozenset(p) for p in x} - {frozenset(p) for p in RP.without_models(x, RP.NOT_TEMPERATURE_0)}
    assert gone(same) == {frozenset(("gpt-5.4", "gpt-5.4-mini"))}
    assert gone(cross) == {frozenset(p) for p in cross if set(p) & RP.NOT_TEMPERATURE_0} and len(gone(cross)) == 34
    assert len(RP.without_models(same, RP.NOT_TEMPERATURE_0)) == 4 and len(RP.without_models(cross, RP.NOT_TEMPERATURE_0)) == 51
    assert gone(RP.SAME_PAIRS) == set() and len(gone(CROSS)) == 4 and all("gemini-3.5-flash" in p for p in gone(CROSS))


def test_report_section_9(monkeypatch):
    a, b = runs(n_findings=30)
    seen = {"p1": [], "ext": []}
    p1, ext = P.p1, P.p1_extended
    monkeypatch.setattr(P, "p1", lambda ds, same, maj, *x, **k: seen["p1"].append((same, maj)) or p1(ds, same, maj, *x, **k))
    monkeypatch.setattr(P, "p1_extended", lambda ds, s, c, *x, **k: seen["ext"].append((s, c)) or ext(ds, s, c, *x, **k))
    monkeypatch.setattr(RP, "confirmatory_gate", lambda *x: None)
    monkeypatch.setattr(RP, "difficulty_lines", lambda *x: [])
    monkeypatch.setattr(RP, "is_pilot", lambda ds: False)
    text = RP.build(a, b, TH, pilot=False)
    sec = text.split("## 9. Sensitivity")[1]
    assert sec.count("Sensitivity (a)") == 4 and sec.count("Sensitivity (b)") == 4
    assert sec.count("no category (sensitivity)") == 4
    assert all(s == RP.SAME_PAIRS and sorted(m) == sorted(set(RP.MAJORITY) - {"gemini-3.5-flash"}) for s, m in seen["p1"][-2:])
    b_part = sec.split("Sensitivity (b)", 1)[1]
    assert all(m not in b_part for m in RP.NOT_TEMPERATURE_0)         # no row or list with a dropped model
    assert [(len(s), len(c)) for s, c in seen["ext"][-2:]] == [(4, 51)] * 2
    monkeypatch.setattr(RP, "is_pilot", lambda ds: True)
    pilot = RP.build(a, b, TH, pilot=True)
    RP.CI_NOTES.clear()
    assert "## 9." not in pilot                                      # BFCL + DeepSWE only
    assert text.split("## 9.")[0].count("Sensitivity (a)") == 0
