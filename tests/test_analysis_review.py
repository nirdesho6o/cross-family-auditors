"""Review tests for analysis/ (2026-11-27). No real responses or verdicts are read: load_real is only
called on an empty temp raw file, and the one test that opens the committed raw files runs only with
REAL_DATA_TESTS=1 and reads only each record's keys and status (_keys_and_status stops at the status value,
before parsed and response; review-2 #10, review-3 #4). Tests marked xfail(strict=True) document a defect found in review; they
start passing (and so fail as XPASS) once it is fixed, at which point remove the marker."""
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

TH = {"saturation_min_errors": 5, "n_boot": 200, "seed": 7, "p1_expected_difference": 0.15,
      "p1_refute_point_threshold": 0.05, "p2_max_fraction_of_independent_gain": 0.5, "p3_min_margin": 0.10,
      "pilot_no_verdicts": True, "bca_if_percentile_coverage_below": 0.92}


# ---------------------------------------------------------------- pre-registered constants

def test_thresholds_match_prereg_section_11():
    th = json.load(open(os.path.join(ROOT, "analysis", "thresholds.json")))
    assert th["saturation_min_errors"] == 5 and th["n_boot"] == 10000 and th["seed"] == 20261126
    assert th["p1_refute_point_threshold"] == 0.05 and th["p2_max_fraction_of_independent_gain"] == 0.5
    assert th["p3_min_margin"] == 0.10 and th["pilot_no_verdicts"] is True


def test_pair_construction():
    assert RP.SAME_PAIRS == [("glm-5.2", "glm-5.3-flash"), ("qwen3.5-397b", "qwen3.8-27b")]
    assert sorted(RP.MAJORITY) == sorted(["glm-5.2", "qwen3.5-397b", "deepseek-v4-flash", "gemini-3.5-flash",
                                          "muse-spark-1.3"])
    ds = S.make(n_findings=40, seed=1)
    r = P.p1(ds, RP.SAME_PAIRS, RP.MAJORITY, {**TH, "n_boot": 0})
    cross = {frozenset(p["pair"]) for p in r["cross_pairs"]}
    assert len(cross) == 10 and cross == {frozenset(p) for p in itertools.combinations(RP.MAJORITY, 2)}
    assert not cross & {frozenset(p) for p in RP.SAME_PAIRS}
    assert "gemma-4-31b-it" not in RP.MAJORITY


def test_cross_saturation_fixed_in_bootstrap():
    """Pairs failing saturation on the full data stay out of every resample's cross mean."""
    rates = {"deepseek-v4-flash": {"fail": 0.02, "pass": 0.2}}
    ds = S.make(n_findings=60, rates=rates, planted={S.SAME_PAIRS[0]: {"fail": 0.5}, S.SAME_PAIRS[1]: {"fail": 0.5}},
                seed=21)
    r = P.p1(ds, S.SAME_PAIRS, S.MAJORITY, TH)
    kept = [tuple(p["pair"]) for p in r["cross_pairs"] if p["saturation_ok"]]
    d = ds.subset(ds.labels == "fail")
    E = {m: d.errors(m) for m in S.MODELS}

    def stat(idx):
        sp = [core.phi(E[a][idx], E[b][idx]) for a, b in S.SAME_PAIRS]
        cp = [x for x in (core.phi(E[a][idx], E[b][idx]) for a, b in kept) if math.isfinite(x)]
        return float(np.mean(sp) - np.mean(cp)) if all(map(math.isfinite, sp)) and cp else math.nan
    manual = core.ci(core.bootstrap(stat, len(d.case_ids), d.findings, TH["n_boot"], TH["seed"]))
    assert {k: r["ci_findings"][k] for k in manual} == manual and r["ci_findings"]["method"] == "percentile"


def test_p2_primary_has_no_ties():
    ds = S.make(n_findings=60, invalid_share=0.5, seed=3)
    assert P.p2(ds, S.MAJORITY, TH)["n_majority_ties_dropped"] == 0


# ---------------------------------------------------------------- real-data joins (no responses read)

@pytest.fixture
def empty_real(monkeypatch, tmp_path):
    """A temp results dir holding one empty raw.jsonl, a manifest listing it, and that manifest standing in for
    its blob at the data-frozen tag. load_real reads results/raw.jsonl from it by default."""
    ok = tmp_path / "APPROVED"; ok.write_text("")
    monkeypatch.setattr(D, "APPROVAL", str(ok))
    res = tmp_path / "results"; res.mkdir()
    (res / "raw.jsonl").write_text("")
    man = tmp_path / "raw_manifest.json"; man.write_text(json.dumps({"sha256": D.raw_hashes(str(res))}))
    monkeypatch.setattr(D, "RESULTS", str(res)); monkeypatch.setattr(D, "RAW_MANIFEST", str(man))
    monkeypatch.setattr(D, "manifest_at_tag", lambda: man.read_bytes())
    return lambda b, **k: D.load_real(b, **k)


def test_answerable_join_uses_final_label_yes(empty_real):
    ds = empty_real(("bfcl",))
    final = {r["case_id"]: r["final_label"] for r in map(json.loads, open(os.path.join(ROOT, "data", "answerability_final.jsonl")))}
    cases = {r["case_id"]: r for r in map(json.loads, open(os.path.join(ROOT, "data", "cases.jsonl")))}
    assert len(ds.case_ids) == 44 and int(ds.answerable.sum()) == 34
    for i, c in enumerate(ds.case_ids):
        assert ds.answerable[i] == (final[c] == "yes")
        assert ds.labels[i] == cases[c]["label"] and ds.findings[i] == cases[c]["finding_slug"]
    assert all(all(x is None for x in v) for v in ds.verdicts.values())


def test_deepswe_answerability_not_silently_false(empty_real, monkeypatch):
    """review-1 #1 (silent-drop half), review-2 #1: DeepSWE cases without a final answerability label: loading them
    is refused instead of setting them to not answerable."""
    monkeypatch.setattr(D, "deepswe_labels", lambda: {})          # past the label-freeze gate (s11 2026-12-24)
    with pytest.raises(ValueError, match="no answerability label.*deepswe: 71"):
        empty_real(("bfcl", "deepswe"), extended=True)
    empty_real(("bfcl",))                        # BFCL alone is fully labelled and still loads


def test_is_pilot_uses_the_answerable_population():
    """review-2 #1: BFCL + DeepSWE data where no DeepSWE case is answerable is a pilot (verdicts would be computed
    on BFCL answerable cases alone), so no verdict is printed."""
    r1, r2, capped = _bfcl_inputs()
    for d in (r1, r2):
        d.benchmark[::2] = "deepswe"
        d.answerable[d.benchmark == "deepswe"] = False
    assert "deepswe" in set(r1.benchmark) and RP.is_pilot(r1)
    text = RP.build(r1, r2, {**TH, "n_boot": 0}, capped, pilot=False)
    RP.CI_NOTES.clear()
    assert "decision: **no verdict" in text
    for v in ("decision: **supported", "decision: **refuted", "decision: **inconclusive", "Prediction holds:"):
        assert v not in text, v


def test_duplicate_records_refused():
    recs = [{"model": "m", "case_id": "c1", "prompt_hash": "h", "settings_hash": "s", "status": "ok", "parsed": p}
            for p in ("pass", "fail")]
    with pytest.raises(Exception):
        D.verdicts_from_records(recs, ["m"], ["c1"], {"c1": "h"}, {"m": "s"})


# ---------------------------------------------------------------- decision rules

def test_p1_nan_ci_is_not_supported():
    r = {"same_pairs": [{"saturation_ok": True, "phi": 0.6}, {"saturation_ok": True, "phi": 0.6}],
         "difference": 0.3, "median_cross": 0.1, "ci_findings": {"lo": math.nan, "hi": math.nan}}
    assert P.p1_decision(r, TH)[0] not in ("supported", "partially supported", "not supported")


# ---------------------------------------------------------------- report

def _bfcl_inputs():
    r1, r2, capped = RP.synthetic_inputs()
    for d in (r1, r2):
        d.benchmark[:] = "bfcl"
    return r1, r2, capped


def _confirmatory_rows(ds, cov0=0.93, sizes=None):
    import collections
    if sizes is None:                                     # computed here, independently of report.fail_cluster_sizes
        sizes = sorted(collections.Counter(ds.findings[np.asarray(ds.answerable, bool) & (ds.labels == "fail")]).values())
    return [{"label": RP.CONFIRMATORY_COVERAGE_LABEL, "method": m, "planted_phi": p, "reps": 200, "cluster_sizes": sizes,
             "coverage": cov0 if (m, p) == ("percentile", 0.0) else 0.94} for m in ("percentile", "bca") for p in (0.5, 0.0)]


def _allow_confirmatory(monkeypatch, tmp_path, th, ds):
    """A coverage file with BFCL+DeepSWE-size rows on ds's cluster sizes, percentile coverage above the s11
    threshold, so the gate lets a percentile analysis through."""
    f = tmp_path / "cov_confirmatory.json"
    f.write_text(json.dumps(_confirmatory_rows(ds)))
    monkeypatch.setattr(RP, "COVERAGE_FILE", str(f))
    return th


def _confirmatory_inputs():
    r1, r2, capped = _bfcl_inputs()
    for d in (r1, r2):
        d.benchmark[::2] = "deepswe"
    assert not RP.is_pilot(r1)
    return r1, r2, capped


def test_confirmatory_build_refused_until_coverage_and_bca_rule(tmp_path, monkeypatch):
    """review-2 #6, review-3 #2: the s11 rule is decided in code. BFCL+DeepSWE data is refused without coverage rows
    at that size on the data's own cluster sizes; with percentile coverage below 0.92 it is refused unless
    ci_method is 'bca'; BFCL-only (pilot) data is not gated."""
    r1, r2, capped = _confirmatory_inputs()
    th = {**TH, "n_boot": 0}
    f = tmp_path / "cov.json"; monkeypatch.setattr(RP, "COVERAGE_FILE", str(f))
    build = lambda t: RP.build(r1, r2, t, capped, pilot=False)
    f.write_text(json.dumps(_cov_rows()))                                  # BFCL-size rows only
    with pytest.raises(PermissionError, match="coverage at the real BFCL\\+DeepSWE size"):
        build(th)
    f.write_text(json.dumps(_confirmatory_rows(r1, cov0=0.90)))
    with pytest.raises(PermissionError, match="requires ci_method 'bca'"):
        build({**th, "bca_rule_applied": True})                             # reviewer's case: the old manual flag passed it
    with pytest.raises(PermissionError, match="percentile coverage 90.0% is below 92%.*requires ci_method 'bca'"):
        build(th)                                                           # 0.90 + percentile: refused
    assert "decision: **" in build({**th, "ci_method": "bca"})              # 0.90 + BCa: allowed
    f.write_text(json.dumps(_confirmatory_rows(r1, cov0=0.93)))
    assert "decision: **" in build(th)                                      # 0.93 + percentile: allowed
    f.write_text(json.dumps(_confirmatory_rows(r1, cov0=0.93, sizes=[1] * 30)))
    with pytest.raises(PermissionError, match="not simulated on this data's cluster sizes"):
        build(th)
    f.write_text(json.dumps([{**r, "coverage": None} if (r["method"], r["planted_phi"]) == ("percentile", 0.0) else r
                             for r in _confirmatory_rows(r1)]))
    with pytest.raises(PermissionError, match="no defined percentile coverage"):
        build(th)
    RP.CI_NOTES.clear()
    p1_, p2_, c_ = _bfcl_inputs()
    RP.build(p1_, p2_, th, c_)                                             # pilot: not gated
    RP.CI_NOTES.clear()


def test_bfcl_only_data_never_gets_verdicts():
    r1, r2, capped = _bfcl_inputs()
    text = RP.build(r1, r2, {**TH, "n_boot": 30}, capped, pilot=False)
    for v in ("decision: **supported", "decision: **refuted", "decision: **inconclusive", "decision: **partially",
              "decision: **not supported", "Prediction holds:"):
        assert v not in text, v


def test_exclude_invalid_alongside_every_p1():
    r1, r2, capped = _bfcl_inputs()
    text = RP.build(r1, r2, {**TH, "n_boot": 30}, capped)
    blocks = [l for l in text.splitlines() if l.startswith("**") and "decision:" in l and "PASS class" not in l]
    excl = [l for l in blocks if "invalid excluded" in l or "invalid answers excluded" in l]
    assert len(excl) * 2 == len(blocks), blocks


def _sections(text):
    """{'## heading': [lines]} for each '## ' section of a report."""
    out, cur = {}, None
    for l in text.splitlines():
        if l.startswith("## "):
            cur = l; out[cur] = []
        elif cur:
            out[cur].append(l)
    return out


def test_all_cases_labelled_exploratory():
    """#6, review-2 #4: P1 on all scorable cases sits in section 5 (exploratory), under an 'Exploratory —' title,
    and in no pre-registered section."""
    r1, r2, capped = _bfcl_inputs()
    text = RP.build(r1, r2, {**TH, "n_boot": 30}, capped)
    RP.CI_NOTES.clear()
    where = {h: [l for l in ls if "all scorable cases" in l] for h, ls in _sections(text).items()}
    found = {h: ls for h, ls in where.items() if ls}
    assert list(found) == ["## 5. Exploratory (not pre-registered predictions)"], list(found)
    assert len(found[list(found)[0]]) == 2                                    # invalid = error and excluded
    assert all(l.startswith("**Exploratory — P1 on all scorable cases") for ls in found.values() for l in ls)


def test_p1_and_p3_use_cases_every_model_answered():
    """#11: a case one model did not answer is dropped from the whole comparison, for every pair."""
    ds = S.make(n_findings=40, planted={S.SAME_PAIRS[0]: {"fail": 0.5}}, seed=31)
    fail_idx = np.flatnonzero(ds.labels == "fail")
    ds.verdicts["muse-spark-1.3"][fail_idx[:3]] = None          # muse did not answer 3 FAIL cases
    r = P.p1(ds, S.SAME_PAIRS, S.MAJORITY, {**TH, "n_boot": 0})
    n_fail = len(fail_idx)
    assert r["n_cases"] == n_fail - 3 and r["n_dropped_unanswered"] == 3
    assert all(p["n_cases"] == n_fail - 3 for p in r["same_pairs"] + r["cross_pairs"])   # incl. pairs without muse
    r3 = P.p3(ds, S.MAJORITY, {**TH, "n_boot": 0})
    assert r3["n_cases"] == n_fail - 3 and r3["n_dropped_unanswered"] == 3


def test_cross_pair_undefined_share_reported():
    """#10: per result, the share of resamples in which each kept cross pair was undefined."""
    ds = S.make(n_findings=12, cases_per_finding=4, fail_share=0.9, seed=41)
    v = ds.verdicts["muse-spark-1.3"]
    fail = np.flatnonzero(ds.labels == "fail")
    v[fail] = "fail"; v[fail[0]] = "pass"           # muse: exactly one FAIL-class error -> often undefined
    r = P.p1(ds, S.SAME_PAIRS, S.MAJORITY, {**TH, "saturation_min_errors": 1, "n_boot": 300})
    share = r["cross_undefined_share"]
    kept = {f"{a} / {b}" for a, b in (tuple(p["pair"]) for p in r["cross_pairs"] if p["saturation_ok"])}
    assert set(share) == kept and all(0 <= x <= 1 for x in share.values())
    muse = [x for k, x in share.items() if "muse" in k]
    assert muse and all(0.2 < x < 0.6 for x in muse), muse           # ~ (11/12)^12 = 0.35 of resamples
    assert all(x == 0 for k, x in share.items() if "muse" not in k)
    assert "cross_undefined_in_resample" in P.INTERPRETATIONS


def test_refute_rule_change_flagged_in_report():
    """#12: the s11 refute rule is kept and the report flags it as a change from s7."""
    r1, r2, capped = _bfcl_inputs()
    text = RP.build(r1, r2, {**TH, "n_boot": 30}, capped)
    assert RP.REFUTE_RULE_NOTE in text and "§7" in RP.REFUTE_RULE_NOTE and "§11" in RP.REFUTE_RULE_NOTE
    r = {"pair": None, "decision": "refuted", "decision_reason": "point estimate < 0.05", "class": "fail",
         "n_cases": 1, "models_in_comparison": [], "n_dropped_unanswered": 0, "n_findings": 1, "difference": 0.01,
         "mean_same": 0, "mean_cross": 0, "n_cross_defined": 1, "n_cross": 1, "median_cross": 0,
         "difference_inclusive": 0, "cross_failing_saturation": [], "same_pairs": [], "cross_pairs": [],
         "refute_point_threshold": 0.05, "ci_findings": {"lo": 0.004, "hi": 0.02, "share_undefined": 0}}
    flagged = lambda **k: "changes §7" in RP.p1_lines({**r, **k}, "t")[0]
    assert flagged()                                                          # CI excludes 0, 0 < 0.01 < 0.05
    # review-2 #11: no flag where s7 refutes too
    assert not flagged(difference=-0.02, decision_reason="point estimate <= 0")                 # <= 0
    assert not flagged(difference=0.0, decision_reason="point estimate <= 0")
    assert not flagged(ci_findings={"lo": -0.03, "hi": 0.05, "share_undefined": 0})            # CI includes 0
    assert not flagged(ci_findings={"lo": 0.0, "hi": 0.05, "share_undefined": 0})              # 0 on the bound
    assert not flagged(decision="inconclusive")
    # review-3 #3: 0 < estimate < 0.05 with an undefined or absent CI - s7 would not refute, so flag it
    assert flagged(ci_findings={"lo": math.nan, "hi": math.nan, "share_undefined": 1.0})
    assert flagged(ci_findings=None)
    assert "changes §7" in RP.p1_lines({k: v for k, v in r.items() if k != "ci_findings"}, "t")[0]
    assert not flagged(difference=-0.01, ci_findings=None)
    ds = S.make(n_findings=10, seed=3)
    assert P.p1(ds, S.SAME_PAIRS, S.MAJORITY, {**TH, "n_boot": 0})["refute_point_threshold"] == 0.05


def test_independence_prediction_uses_observed_voting_rule():
    """#13: per case, majority of the valid voters there (ties dropped), given each model's per-class accuracy."""
    acc = [0.9, 0.7, 0.6, 0.8, 0.55]
    # case 0: all five vote; case 1: model 4 invalid -> four voters, ties dropped
    def brute(ps):
        win = tie = 0.0
        for bits in itertools.product([0, 1], repeat=len(ps)):
            pr = np.prod([p if b else 1 - p for p, b in zip(ps, bits)])
            k = sum(bits)
            if 2 * k > len(ps): win += pr
            elif 2 * k == len(ps): tie += pr
        return win / (1 - tie)
    # build a FAIL-class matrix whose valid-answer accuracies are exactly acc: 10 cases per model
    n = 10
    C = np.zeros((5, n + 2))
    for i, a in enumerate(acc):
        C[i, :n] = [1] * round(a * n) + [0] * (n - round(a * n))
    C[:, n] = 1; C[:, n + 1] = 1; C[4, n + 1] = np.nan              # the two probe cases
    accs = [np.nanmean(r) for r in C]
    labels = np.array(["fail"] * (n + 2))
    C2 = np.concatenate([C, C], axis=1); labels2 = np.array(["fail"] * (n + 2) + ["pass"] * (n + 2))
    got = core.independent_majority_ba(C2, labels2)
    exp_full, exp_four = brute(accs), brute(accs[:4])
    expected = (n + 1) / (n + 2) * exp_full + 1 / (n + 2) * exp_four            # mean over the class's cases
    assert got == pytest.approx(expected)


def test_independence_prediction_unchanged_when_everyone_votes():
    C = (np.random.default_rng(0).random((5, 40)) < 0.7).astype(float)
    labels = np.array(["fail"] * 20 + ["pass"] * 20)
    exp = np.mean([core.poisson_binomial_at_least([C[i, m].mean() for i in range(5)], 3)
                   for m in (labels == "fail", labels == "pass")])
    assert core.independent_majority_ba(C, labels) == pytest.approx(exp)


FROZEN_SIZES = [1, 1, 1, 1, 1, 1, 1, 2, 3, 3, 4]   # BFCL answerable FAIL cases per finding (frozen labels)


def _cov_rows(cov0=0.81, sizes=FROZEN_SIZES, bca0=None):
    base = {"label": "bfcl_real", "n_findings": 11, "fail_cases": 19, "reps": 200, "error_rate_assumed": 0.3,
            "cluster_sizes": sizes}
    rows = [{**base, "method": "percentile", "planted_phi": 0.5, "coverage": 0.9, "mean_ci_width": 0.78},
            {**base, "method": "percentile", "planted_phi": 0.0, "coverage": cov0, "mean_ci_width": 0.79}]
    if bca0 is not None:
        rows += [{**base, "method": "bca", "planted_phi": 0.5, "coverage": 0.975, "mean_ci_width": 0.9},
                 {**base, "method": "bca", "planted_phi": 0.0, "coverage": bca0, "mean_ci_width": 0.85}]
    return rows + [{"label": "40_findings", "method": "percentile", "n_findings": 36, "fail_cases": 76, "planted_phi": 0.5,
                    "reps": 200, "error_rate_assumed": 0.3, "coverage": 0.915, "mean_ci_width": 0.43, "cluster_sizes": None}]


def test_pilot_caveat_uses_bfcl_real_size(tmp_path, monkeypatch):
    f = tmp_path / "cov.json"; f.write_text(json.dumps(_cov_rows()))
    monkeypatch.setattr(RP, "COVERAGE_FILE", str(f))
    c = RP.coverage_caveat()
    assert "19 cases, 11 findings" in c and "90.0%" in c and "16 findings" not in c


def test_coverage_caveat_describes_both_methods(tmp_path, monkeypatch):
    """review-2 #7: the caveat names both methods and compares each row with the s11 threshold; it does not
    call every row short of nominal when a BCa row is above it."""
    f = tmp_path / "cov.json"; f.write_text(json.dumps(_cov_rows(cov0=0.80, bca0=0.805)))
    monkeypatch.setattr(RP, "COVERAGE_FILE", str(f))
    c = RP.coverage_caveat()                       # defaults: percentile CIs, s11 threshold 0.92
    assert "(percentile and BCa)" in c and "Both fall short" not in c and "percentile CI for phi" not in c
    assert "BCa (planted phi 0.5): 97.5%" in c and "use the percentile method" in c
    below, above = c.split("Below the PREREG §11 threshold of 92%: ")[1].split(". At or above it: ")
    assert above.startswith("BCa (planted phi 0.5)") and "BCa (planted phi 0.5)" not in below
    assert "percentile (planted phi 0.0)" in below and "BCa (planted phi 0.0)" in below
    f.write_text(json.dumps(_cov_rows(cov0=0.80, bca0=0.805) + [{**_cov_rows()[0], "method": "bca", "planted_phi": 0.25,
                                                                 "coverage": 0.915}]))
    assert "BCa (planted phi 0.25): 91.5%" in RP.coverage_caveat()        # not rounded up to the threshold


def test_coverage_none_prints_undefined(tmp_path, monkeypatch):
    """review-3 #5: coverage_study writes coverage None when no repetition gave a defined CI; the caveat, the CI
    notes, the larger-size rows and the first line print 'undefined' instead of crashing."""
    rows = [{**r, "coverage": None, "mean_ci_width": None} if r.get("method") == "percentile" else r
            for r in _cov_rows(bca0=0.805)]
    f = tmp_path / "cov.json"; f.write_text(json.dumps(rows))
    monkeypatch.setattr(RP, "COVERAGE_FILE", str(f))
    c = RP.coverage_caveat()
    assert "percentile (planted phi 0.0): undefined (mean width undefined)" in c
    assert "Undefined (no defined CI in any repetition): percentile (planted phi 0.5), percentile (planted phi 0.0)" in c
    assert "40-finding design (36 findings, ~76 cases in the FAIL class), percentile (planted phi 0.5): undefined" in c
    assert RP.pilot_ci_notes("percentile")["phi"] == "sim. coverage undefined at BFCL size (percentile)"
    assert "undefined in" not in RP.pilot_ci_notes("bca")["phi"]
    assert "undefined simulated coverage" in RP.pilot_first_line("percentile")


def test_coverage_study_uses_cluster_sizes_from_frozen_labels():
    """review-2 #3: the bfcl_real configuration has the frozen labels' cluster structure, not 8x2 + 3x1."""
    from analysis import coverage_study as C
    assert C.bfcl_fail_cluster_sizes() == FROZEN_SIZES
    label, make, sizes = C.configs()[0]
    d = make(10_000, 0.0)
    import collections
    assert label == "bfcl_real" and sizes == FROZEN_SIZES
    assert sorted(collections.Counter(d.findings).values()) == FROZEN_SIZES and set(d.labels) == {"fail"}


def test_tests_do_not_write_to_results(monkeypatch):
    """Tests write their artifacts to a temp path unless explicitly told otherwise."""
    import importlib
    monkeypatch.delenv("LEAKAGE_OVERLAPS_OUT", raising=False)
    sys.path.insert(0, os.path.join(ROOT, "tests"))
    L = importlib.import_module("test_leakage")
    assert not os.path.abspath(L.overlaps_out_path()).startswith(os.path.join(ROOT, "results"))


def test_bca_matches_a_textbook_case_and_differs_from_percentile_when_skewed():
    """#7 (implemented early): BCa equals percentile when z0 = 0 and a = 0, and shifts with skew."""
    vals = list(np.linspace(-1, 1, 2001))
    c = core.ci_bca(vals, 0.0, [0.1, -0.1, 0.1, -0.1])          # symmetric -> z0 = 0, a = 0
    p = core.ci(vals)
    assert c["lo"] == pytest.approx(p["lo"], abs=1e-3) and c["hi"] == pytest.approx(p["hi"], abs=1e-3)
    skew = list(np.random.default_rng(0).exponential(1.0, 4000))
    cb = core.ci_bca(skew, 0.7, [0.5, 0.6, 0.9, 1.4, 0.65])
    assert cb["lo"] != pytest.approx(core.ci(skew)["lo"], abs=1e-3)


def test_ci_method_switch_reaches_every_ci():
    ds = S.make(n_findings=30, planted={S.SAME_PAIRS[0]: {"fail": 0.5}, S.SAME_PAIRS[1]: {"fail": 0.5}}, seed=51)
    th = {**TH, "n_boot": 100, "ci_method": "bca"}
    r = P.p1(ds, S.SAME_PAIRS, S.MAJORITY, th)
    assert r["ci_findings"]["method"] == "bca" and r["ci_cases"]["method"] == "bca"
    assert all(p["ci_findings"]["method"] == "bca" for p in r["same_pairs"] + r["cross_pairs"])
    assert P.p2(ds, S.MAJORITY, th)["ci_observed_gain"]["method"] == "bca"
    assert P.p3(ds, S.MAJORITY, th)["ci_findings"]["method"] == "bca"


def test_pilot_report_prints_coverage_next_to_every_ci():
    r1, r2, capped = _bfcl_inputs()
    text = RP.build(r1, r2, {**TH, "n_boot": 30}, capped)
    ci_lines = [l for l in text.splitlines() if "CI [" in l or "] (" in l or l.count("[") >= 2 and l.startswith("|")]
    import re
    n_ci = len(re.findall(r"\[-?\d\.\d{3}, -?\d\.\d{3}\]|\[undefined, undefined\]", text))
    n_notes = len(re.findall(r"\[(sim\. coverage [^\]]+|coverage not simulated[^\]]*)\]", text))
    assert n_ci > 0 and n_notes == n_ci, (n_ci, n_notes)
    RP.CI_NOTES.clear()


def test_pilot_report_first_line_is_coverage_disclaimer(tmp_path, monkeypatch):
    """review-2 #3: the first line carries the computed coverage (planted phi 0, CI method in use) from the coverage
    file, built on the frozen cluster sizes; nothing is hardcoded and rows of an older design are ignored."""
    r1, r2, capped = _bfcl_inputs()
    f = tmp_path / "cov.json"
    monkeypatch.setattr(RP, "COVERAGE_FILE", str(f))
    f.write_text(json.dumps(_cov_rows(cov0=0.734)))
    first = RP.build(r1, r2, {**TH, "n_boot": 0}, capped).splitlines()[0]
    assert first.startswith("At BFCL size the nominal 95% CI covers only ~73% under no correlation (percentile CI; 200 ")
    assert first.endswith("these results are descriptive and are not evidence for or against P1.")
    f.write_text(json.dumps(_cov_rows(cov0=0.734, sizes=[2] * 8 + [1] * 3)))   # old design: not used
    first = RP.build(r1, r2, {**TH, "n_boot": 0}, capped).splitlines()[0]
    assert "73%" not in first and "no simulated coverage" in first
    RP.CI_NOTES.clear()


# ---------------------------------------------------------------- review #16 (minor)

def test_p2_best_single_model_none_when_a_balanced_accuracy_is_nan():
    """#16: argmax over a list containing nan picked the nan model."""
    ds = S.make(n_findings=30, seed=11)
    v = ds.verdicts["muse-spark-1.3"].copy()
    v[ds.labels == "pass"] = "invalid"          # excluded -> muse has no PASS-class answers -> BA nan
    ds.verdicts["muse-spark-1.3"] = v
    r = P.p2(ds, S.MAJORITY, {**TH, "n_boot": 0}, invalid="exclude")
    assert not math.isfinite(r["best_single_ba"]) and r["best_single_model"] is None


def test_answerability_hash_checked_against_meta(tmp_path, monkeypatch, empty_real):
    """#16: the answerability file is checked against the sha256 frozen in its meta file."""
    D.check_answerability_hash()                 # the committed file matches
    bad = tmp_path / "ans.jsonl"; bad.write_text(open(D.ANSWERABILITY).read() + "\n")
    with pytest.raises(ValueError, match="does not match"):
        D.check_answerability_hash(str(bad))
    monkeypatch.setattr(D, "ANSWERABILITY", str(bad))
    with pytest.raises(ValueError, match="does not match"):
        empty_real(("bfcl",))                    # load_real refuses a changed file


# ---------------------------------------------------------------- review #8

def test_deepswe_pass_cases_never_in_pass_class_analyses(monkeypatch, tmp_path):
    """#8: DESIGN 7.4 - DeepSWE PASS class is not analysed. Every PASS-class computation in the report
    (PASS-class P1, gemini/gemma PASS row, and, review-2 #5, the per-model table and pooled phi/kappa) must see
    BFCL PASS cases only."""
    r1, r2, capped = _bfcl_inputs()
    for d in (r1, r2):
        d.benchmark[::2] = "deepswe"
    seen = []
    real_pair, real_p1 = P.pair_result, P.p1

    def pair_spy(ds, a, b, cls, th, *x, **k):
        if cls == "pass":
            seen.append(set(ds.subset(ds.labels == "pass").benchmark))
        return real_pair(ds, a, b, cls, th, *x, **k)

    def p1_spy(ds, *x, cls="fail", **k):
        if cls == "pass":
            seen.append(set(ds.subset(ds.labels == "pass").benchmark))
        return real_p1(ds, *x, cls=cls, **k)

    # review-2 #5: the per-model table and pooled phi/kappa use both classes, so every call must see BFCL PASS only
    both_cls = {"per_model": [], "pooled_pair": []}
    real_pm, real_pp = P.per_model, P.pooled_pair

    def pm_spy(ds, *x, **k):
        both_cls["per_model"].append(set(ds.subset(ds.labels == "pass").benchmark))
        return real_pm(ds, *x, **k)

    def pp_spy(ds, *x, **k):
        both_cls["pooled_pair"].append(set(ds.subset(ds.labels == "pass").benchmark))
        return real_pp(ds, *x, **k)

    monkeypatch.setattr(P, "pair_result", pair_spy)
    monkeypatch.setattr(P, "p1", p1_spy)
    monkeypatch.setattr(P, "per_model", pm_spy)
    monkeypatch.setattr(P, "pooled_pair", pp_spy)
    RP.build(r1, r2, _allow_confirmatory(monkeypatch, tmp_path, {**TH, "n_boot": 0}, r1), capped)
    RP.CI_NOTES.clear()
    assert seen and all(s <= {"bfcl"} for s in seen), seen
    for fn, calls in both_cls.items():
        assert calls and all(s <= {"bfcl"} for s in calls), (fn, calls)
    assert int(((r1.labels == "pass") & (r1.benchmark == "deepswe")).sum()) > 0   # there was something to drop


# ---------------------------------------------------------------- review #14

def test_p2_p3_secondaries_and_error_counts():
    """#14: P3 has an exclude-invalid version; P2 and P3 carry case-level CIs; both report error counts."""
    ds = S.make(n_findings=30, invalid_share=0.3, seed=5)
    th = {**TH, "n_boot": 50}
    for inv in ("error", "exclude"):
        p2 = P.p2(ds, S.MAJORITY, th, invalid=inv)
        p3 = P.p3(ds, S.MAJORITY, th, invalid=inv)
        assert p2["ci_observed_gain_cases"]["method"] == "percentile" and p3["ci_cases"]["method"] == "percentile"
        assert set(p2["errors"]) == set(S.MAJORITY) and set(p3["errors"]) == set(S.MAJORITY)
        assert p3["invalid"] == inv
    e_err = P.p3(ds, S.MAJORITY, {**th, "n_boot": 0}, invalid="error")
    e_exc = P.p3(ds, S.MAJORITY, {**th, "n_boot": 0}, invalid="exclude")
    assert any(e_exc["errors"][m] < e_err["errors"][m] for m in S.MAJORITY)      # invalids left out
    assert any(e_exc["n_valid"][m] < e_err["n_valid"][m] for m in S.MAJORITY)


def test_p3_margin_nan_when_any_recall_undefined():
    """review-2 #8: with one model's FAIL answers all invalid (excluded), its recall is undefined and the margin is
    NaN whatever the order of the majority list (statistics.median on a list with NaN is order-dependent)."""
    ds = S.make(n_findings=30, seed=12)
    v = ds.verdicts["muse-spark-1.3"].copy()
    v[ds.labels == "fail"] = "invalid"
    ds.verdicts["muse-spark-1.3"] = v
    others = [m for m in S.MAJORITY if m != "glm-5.2"]
    for perm in itertools.permutations(others):
        r = P.p3(ds, ["glm-5.2", *perm], {**TH, "n_boot": 0}, invalid="exclude")
        assert not math.isfinite(r["recall"]["muse-spark-1.3"]) and not math.isfinite(r["margin"]), perm
    assert math.isfinite(P.p3(ds, S.MAJORITY, {**TH, "n_boot": 0}, invalid="error")["margin"])   # defined otherwise


def test_report_prints_p3_exclude_invalid_and_case_level_cis():
    r1, r2, capped = _bfcl_inputs()
    text = RP.build(r1, r2, {**TH, "n_boot": 30}, capped)
    RP.CI_NOTES.clear()
    assert "P3 (secondary: invalid excluded)" in text
    sec4 = text.split("## 4. P2 and P3")[1].split("## 5.")[0]
    # 5-model vote P2 x2 and P3 x2, plus the 7-model vote (PREREG s11 2026-12-15) P2 x2 and P3 x2
    assert sec4.count("case-level CI") == 8 and sec4.count("Errors FAIL/PASS class per model") == 4
    assert sec4.count("7-model vote") == 4


def test_empty_pass_class_gives_undefined_not_a_crash():
    """#8 follow-up: with no BFCL PASS cases (e.g. synthetic or DeepSWE-only data) the PASS-class rows are
    undefined, not an exception."""
    ds = S.make(n_findings=10, seed=2)           # benchmark 'synthetic': no PASS class is analysed
    pop = RP.pass_class_population(ds)
    r = P.pair_result(pop, *RP.EXPLORATORY_PAIR, "pass", {**TH, "n_boot": 20})
    assert r["n_cases"] == 0 and not math.isfinite(r["phi"]) and r["ci_findings"]["n_defined"] == 0


# ---------------------------------------------------------------- review #9

def test_majority_vote_results_recomputed_without_always_on(monkeypatch):
    """#9: DESIGN section 9 - every majority-vote result (P2, P3) is also computed without the always-on models."""
    r1, r2, capped = _bfcl_inputs()
    calls = []
    real_p2, real_p3 = P.p2, P.p3
    monkeypatch.setattr(P, "p2", lambda ds, maj, th, invalid="error": calls.append(("p2", tuple(maj), invalid)) or real_p2(ds, maj, th, invalid))
    monkeypatch.setattr(P, "p3", lambda ds, maj, th, invalid="error": calls.append(("p3", tuple(maj), invalid)) or real_p3(ds, maj, th, invalid=invalid))
    RP.build(r1, r2, {**TH, "n_boot": 0}, capped)
    RP.CI_NOTES.clear()
    no_on = tuple(m for m in RP.MAJORITY if m not in RP.ALWAYS_ON)
    for fn in ("p2", "p3"):
        for inv in ("error", "exclude"):
            assert (fn, tuple(RP.MAJORITY), inv) in calls and (fn, no_on, inv) in calls, (fn, inv, calls)
    assert len(no_on) % 2 == 1      # still an odd majority set


# ---------------------------------------------------------------- review #15

def test_per_model_table_exploratory_with_cis_strata_and_pooled():
    """#15: the per-model table is labelled exploratory (it is DESIGN 7.4, not PREREG), carries CIs, reports
    false-fail rate per PASS control stratum, and pooled phi/kappa is reported."""
    r1, r2, capped = _bfcl_inputs()
    text = RP.build(r1, r2, {**TH, "n_boot": 30}, capped)
    RP.CI_NOTES.clear()
    pre5, sec5 = text.split("## 5. Exploratory")
    assert "| model | n | accuracy" not in pre5 and "per-model" not in pre5.lower()   # not in the pre-registered sections
    assert "Exploratory — per model" in sec5 and "pooled phi / kappa" in sec5
    assert "false-fail rate" in sec5 and "correct-accepted-control" in sec5 and "correct-rejected" in sec5
    pm = P.per_model(r1, ["glm-5.2"], {**TH, "n_boot": 30})["glm-5.2"]
    for k in ("accuracy", "balanced_accuracy", "fail_recall", "pass_recall"):
        assert pm["ci_" + k]["n_defined"] > 0
    st = pm["strata"]["correct-rejected"]
    sel = (r1.stratum == "correct-rejected")
    assert st["metric"] == "false-fail rate" and st["n"] == int(sel.sum())
    assert st["value"] == pytest.approx(np.mean(r1.errors("glm-5.2")[sel]))
    pooled = P.pooled_pair(r1, "glm-5.2", "glm-5.3-flash", TH)
    assert pooled["n_cases"] == len(r1.case_ids)
    assert pooled["phi"] == pytest.approx(core.phi(r1.errors("glm-5.2"), r1.errors("glm-5.3-flash")))


# ---------------------------------------------------------------- raw-results manifest (user item 4, 2026-11-27)

def test_real_data_refused_without_or_against_manifest(tmp_path, monkeypatch, empty_real):
    res = tmp_path / "results"; man = tmp_path / "raw_manifest.json"
    empty_real(("bfcl",))                                          # matches: allowed
    (res / "raw_extra.jsonl").write_text('{"a": 1}\n')
    with pytest.raises(PermissionError, match="differ"):          # file present but not in the manifest
        empty_real(("bfcl",))
    (res / "raw_extra.jsonl").unlink()
    (res / "raw.jsonl").write_text('{"a": 2}\n')
    with pytest.raises(PermissionError, match="differ"):          # changed after the manifest
        empty_real(("bfcl",))
    (res / "raw.jsonl").write_text("")
    man.unlink()
    with pytest.raises(PermissionError, match="no raw-results manifest"):
        empty_real(("bfcl",))


def test_manifest_refuses_unlisted_raw_paths(tmp_path, empty_real):
    """review-2 #2: load_real hashes the file it reads; a path the manifest does not list is refused, wherever it is."""
    res = tmp_path / "results"
    outside = tmp_path / "elsewhere.jsonl"; outside.write_text("")           # same (empty) bytes as the listed file
    with pytest.raises(PermissionError, match="not listed"):
        empty_real(("bfcl",), raw=str(outside))
    other = res / "other.jsonl"; other.write_text("")                       # in results/, not named raw*.jsonl
    with pytest.raises(PermissionError, match="not listed"):
        empty_real(("bfcl",), raw=str(other))
    empty_real(("bfcl",), raw=str(res / "raw.jsonl"))                       # the listed file itself loads


def test_manifest_file_read_is_the_file_hashed(tmp_path, monkeypatch, empty_real):
    """review-2 #2: the raw file is hashed and parsed from one open. If the file changes after the directory-wide
    check (simulated by that check passing on stale hashes), the bytes actually read are refused."""
    res = tmp_path / "results"
    stale = D.raw_hashes(str(res))
    (res / "raw.jsonl").write_text('{"swapped": true}\n')
    monkeypatch.setattr(D, "raw_hashes", lambda results_dir=None: stale)
    with pytest.raises(PermissionError, match="as read"):
        empty_real(("bfcl",))


def test_manifest_must_equal_its_blob_at_the_frozen_tag(tmp_path, monkeypatch, empty_real):
    """review-2 #2: a manifest rewritten after the data-frozen tag (e.g. deleted and regenerated) is refused."""
    monkeypatch.setattr(D, "manifest_at_tag", lambda: b'{"sha256": {}}')
    with pytest.raises(PermissionError, match="differs from its blob at tag data-frozen-v1"):
        empty_real(("bfcl",))


def _frozen_clone(tmp_path):
    """A throwaway local clone with tags, its manifest changed and committed (the real repo is never touched)."""
    import subprocess
    c = tmp_path / "clone"
    run = lambda *a: subprocess.run(["git", "-C", str(c), *a], check=True, capture_output=True)
    subprocess.run(["git", "clone", "-q", "--no-recurse-submodules", ROOT, str(c)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(c), "fetch", "-q", "--tags", ROOT], check=True, capture_output=True)
    m = c / "results" / "raw_manifest.json"
    d = json.loads(m.read_text()); d["written_at"] = "2099-01-01T00:00:00+00:00"; m.write_text(json.dumps(d, indent=1))
    run("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-am", "changed manifest")
    new = subprocess.run(["git", "-C", str(c), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    return c, run, new


def test_frozen_pin_retag_refused(tmp_path, monkeypatch):
    """review-3: re-pointing the tag at a commit with a changed manifest is refused."""
    c, run, new = _frozen_clone(tmp_path)
    monkeypatch.setattr(D, "ROOT", str(c))
    assert D.manifest_at_tag() == open(D.RAW_MANIFEST, "rb").read()          # the clone, before re-tagging
    run("-c", "user.name=t", "-c", "user.email=t@t", "tag", "-f", "-a", "data-frozen-v1", "-m", "re-tag", new)
    with pytest.raises(PermissionError, match="not the pinned a486a685"):
        D.check_raw_manifest(str(c / "results"), str(c / "results" / "raw_manifest.json"))


def test_frozen_pin_shadow_ref_refused(tmp_path, monkeypatch):
    """review-3: a ref refs/data-frozen-v1 (looked up before refs/tags/ by git) pointing at the changed manifest's
    commit does not make the changed manifest pass."""
    c, run, new = _frozen_clone(tmp_path)
    run("update-ref", "refs/data-frozen-v1", new)
    monkeypatch.setattr(D, "ROOT", str(c))
    with pytest.raises(PermissionError, match="differs from its blob"):
        D.check_raw_manifest(str(c / "results"), str(c / "results" / "raw_manifest.json"))


def test_frozen_pin_manifest_sha256_checked(monkeypatch):
    monkeypatch.setattr(D, "FROZEN_MANIFEST_SHA256", "0" * 64)
    with pytest.raises(PermissionError, match="pinned sha256"):
        D.manifest_at_tag()


def test_committed_manifest_equals_blob_at_data_frozen_v1():
    """review-2 #2: the committed results/raw_manifest.json is byte-identical to its blob at data-frozen-v1 (a486a68).
    Reads the manifest only, no raw file."""
    import subprocess
    assert subprocess.run(["git", "-C", ROOT, "rev-parse", "data-frozen-v1^{commit}"], capture_output=True,
                          text=True).stdout.startswith("a486a68")
    assert D.manifest_at_tag() == open(D.RAW_MANIFEST, "rb").read()
    assert D.FROZEN_COMMIT == "a486a685e0f639aced7242a77384f6c72d83b37d"
    import hashlib
    assert hashlib.sha256(open(D.RAW_MANIFEST, "rb").read()).hexdigest() == D.FROZEN_MANIFEST_SHA256


def test_p2_pass_side_bfcl_only_and_inclusive_version_exploratory(monkeypatch, tmp_path):
    """PREREG s11 2026-11-27: P2 (primary and without always-on) sees BFCL PASS cases only; the version with
    DeepSWE PASS cases appears only in section 5 (exploratory)."""
    r1, r2, capped = _bfcl_inputs()
    for d in (r1, r2):
        d.benchmark[::2] = "deepswe"
    calls = []
    real_p2 = P.p2
    monkeypatch.setattr(P, "p2", lambda ds, maj, th, invalid="error": calls.append(
        set(ds.subset(ds.labels == "pass").benchmark)) or real_p2(ds, maj, th, invalid))
    text = RP.build(r1, r2, _allow_confirmatory(monkeypatch, tmp_path, {**TH, "n_boot": 0}, r1), capped)
    RP.CI_NOTES.clear()
    assert sum(c <= {"bfcl"} for c in calls) == 6                 # 5-vote x2, 7-vote x2 (s11 2026-12-15), without always-on x2
    assert sum("deepswe" in c for c in calls) == 2                # the inclusive exploratory version, both treatments
    sec4, sec5 = text.split("## 4. P2 and P3")[1].split("## 5. Exploratory")
    assert "DeepSWE PASS cases included" not in sec4 and sec5.count("P2 with DeepSWE PASS cases included") == 2


# ---------------------------------------------------------------- retried requests (user check, 2026-11-28)

def test_error_then_ok_record_uses_ok_and_is_not_a_duplicate():
    """A request that failed (error / quota_exhausted record, no response) and was later answered (ok record)
    for the same model, case, hashes and replicate: the loader takes the ok verdict and does not raise the
    duplicate error. Record shapes as the runner writes them."""
    key = {"model": "m", "case_id": "c1", "prompt_hash": "p1", "settings_hash": "s1", "replicate": 2}
    recs = [{**key, "status": "error", "parsed": None, "error": "HTTP 503", "retryable": False},
            {**key, "status": "quota_exhausted", "parsed": None, "error": "HTTP 429 daily quota", "retryable": True},
            {**key, "status": "ok", "parsed": "fail"},
            {**key, "case_id": "c2", "status": "error", "parsed": None, "error": "HTTP 429"}]   # never answered
    v = D.verdicts_from_records(recs, ["m"], ["c1", "c2"], {"c1": "p1", "c2": "p1"}, {"m": "s1"}, replicate=2)
    assert list(v["m"]) == ["fail", None]
    # an error record AFTER the ok record changes nothing either
    v = D.verdicts_from_records([recs[2], recs[0]], ["m"], ["c1"], {"c1": "p1"}, {"m": "s1"}, replicate=2)
    assert list(v["m"]) == ["fail"]
    # while two ok records are still refused
    with pytest.raises(ValueError, match="duplicate"):
        D.verdicts_from_records([recs[2], recs[2]], ["m"], ["c1"], {"c1": "p1"}, {"m": "s1"}, replicate=2)


KEY_FIELDS = ("model", "case_id", "prompt_hash", "settings_hash", "replicate", "status")
REAL_DATA = os.environ.get("REAL_DATA_TESTS") == "1"


def _keys_and_status(path):
    """Records of a raw file reduced to KEY_FIELDS without parsing verdicts or responses (review-3 #4). The runner
    writes every key field and status before parsed/response, so each line is cut right after the status value and
    only that head is read, field by field; a line whose head would include parsed or response is refused."""
    import re
    field = re.compile(r'"(model|case_id|prompt_hash|settings_hash|status)": "((?:[^"\\]|\\.)*)"|"(replicate)": (\d+)')
    out = []
    with open(path) as fh:
        for l in fh:
            if not l.strip():
                continue
            i = l.find('"status": "')
            j = l.find('"', i + len('"status": "'))
            assert i >= 0 and j > i, "no status field"
            head = l[:j + 1]
            assert '"parsed"' not in head and '"response"' not in head, "status after parsed/response"
            rec = {}
            for m in field.finditer(head):
                k, v = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), int(m.group(4)))
                rec.setdefault(k, v)
            out.append(rec)
    return out


def test_key_reader_drops_verdicts_and_responses(tmp_path):
    """review-2 #10, review-3 #4: the reader returns keys and status only and never parses past the status value:
    a line whose verdict/response part is not even valid JSON is read without error."""
    rec = {"model": "m", "case_id": "c", "replicate": 2, "prompt_hash": "p", "settings_hash": "s", "status": "ok",
           "parsed": "fail", "response": 'quoted "status": "error" inside', "usage": {"parsed": 1}}
    f = tmp_path / "raw.jsonl"
    f.write_text(json.dumps(rec) + "\n" + json.dumps(rec)[:-40] + "\n")   # second line truncated after status
    r1, r2 = _keys_and_status(str(f))
    assert r1 == r2 == {"model": "m", "case_id": "c", "replicate": 2, "prompt_hash": "p", "settings_hash": "s", "status": "ok"}


@pytest.mark.skipif(not REAL_DATA, reason="reads the committed raw files (keys and status only); set REAL_DATA_TESTS=1")
def test_real_raw_files_retried_cases_resolve_to_their_ok_record():
    """On the committed raw files, keys and status only (no verdicts, no responses, no labels): every
    (model, case, replicate) with an error record and a later ok record has exactly one ok record, so the
    loader's duplicate check cannot fire on it. Opt-in: runs only with REAL_DATA_TESTS=1 (review-3 #4)."""
    import collections
    for f, rep in (("raw.jsonl", 1), ("raw_rep2.jsonl", 2)):
        recs = _keys_and_status(os.path.join(ROOT, "results", f))
        assert all(set(r) <= set(KEY_FIELDS) for r in recs)
        ok = collections.Counter((r["model"], r["case_id"], r["prompt_hash"], r["settings_hash"]) for r in recs if r["status"] == "ok")
        retried = {(r["model"], r["case_id"], r["prompt_hash"], r["settings_hash"]) for r in recs if r["status"] != "ok"}
        assert all(ok[k] <= 1 for k in ok), f
        assert sum(ok[k] == 1 for k in retried) >= 1, f


def test_real_raw_files_test_is_opt_in():
    """review-3 #4: a plain pytest run does not open the real raw files."""
    marks = [m for m in getattr(test_real_raw_files_retried_cases_resolve_to_their_ok_record, "pytestmark", [])
             if m.name == "skipif"]
    assert marks and "REAL_DATA_TESTS" in marks[0].kwargs["reason"] and marks[0].args[0] is (not REAL_DATA)


# ---------------------------------------------------------------- review-2 #12 (minor)

def test_report_docstring_lists_all_cases_p1_as_exploratory():
    sec3 = next(l for l in RP.__doc__.splitlines() if l.strip().startswith("3."))
    sec5 = RP.__doc__.split("  5. ")[1]
    assert "all cases" not in sec3 and "all scorable cases" in sec5


def test_p2_has_a_single_docstring():
    import ast
    tree = ast.parse(open(os.path.join(ROOT, "analysis", "prereg.py")).read())
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "p2")
    strs = [n for n in fn.body if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)]
    assert len(strs) == 1 and P.p2.__doc__.startswith("P2: majority vote") and "invalid='exclude'" in P.p2.__doc__


def test_p2_and_pooled_headings_state_the_pass_side(monkeypatch, tmp_path):
    r1, r2, capped = _confirmatory_inputs()
    text = RP.build(r1, r2, _allow_confirmatory(monkeypatch, tmp_path, {**TH, "n_boot": 0}, r1), capped)
    RP.CI_NOTES.clear()
    sec4, sec5 = text.split("## 4. P2 and P3")[1].split("## 5. Exploratory")
    p2_4 = [l for l in sec4.splitlines() if l.startswith("**P2")]
    assert len(p2_4) == 4 and all("both classes; PASS side BFCL only;" in l for l in p2_4)   # 5- and 7-model votes
    incl = [l for l in sec5.splitlines() if "P2 with DeepSWE PASS cases included" in l]
    assert len(incl) == 2 and all("PASS side BFCL + DeepSWE" in l for l in incl)
    assert "**Exploratory — pooled phi / kappa (both classes; DESIGN 7.4), answerable, invalid = error; PASS cases BFCL only**" in sec5


def test_coverage_caveat_restores_larger_size_rows(tmp_path, monkeypatch):
    rows = _cov_rows() + [{"label": "150_findings", "method": "percentile", "n_findings": 139, "fail_cases": 279,
                           "planted_phi": 0.0, "reps": 200, "error_rate_assumed": 0.3, "coverage": 0.96,
                           "mean_ci_width": 0.24, "cluster_sizes": None}]
    f = tmp_path / "cov.json"; f.write_text(json.dumps(rows))
    monkeypatch.setattr(RP, "COVERAGE_FILE", str(f))
    c = RP.coverage_caveat()
    assert "40-finding design (36 findings, ~76 cases in the FAIL class), percentile (planted phi 0.5): 91.5%" in c
    assert "150-finding design (139 findings, ~279 cases in the FAIL class), percentile (planted phi 0.0): 96.0%" in c
