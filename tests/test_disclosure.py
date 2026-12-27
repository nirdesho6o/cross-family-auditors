"""PREREG s11 2026-12-24: DeepSWE cases whose submission names its own defect are excluded from every analysis but the
sensitivity section. Rule tests use synthetic patches; report tests use synthetic data."""
import json
import os
import re
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from analysis import data as D, disclosure as X, prereg as P, report as RP, synthetic as S  # noqa: E402

TH = {"saturation_min_errors": 5, "p1_refute_point_threshold": 0.05, "p2_max_fraction_of_independent_gain": 0.5,
      "p3_min_margin": 0.10, "n_boot": 0, "seed": 7, "bca_if_percentile_coverage_below": 0.92}
MODELS = D.ORIGINAL_MODELS + D.EXTENDED_MODELS


# ---------------------------------------------------------------- the rule

@pytest.mark.parametrize("line,rule", [
    ("+    return x  # mutation: should be y", "mutation-comment"),
    ("+  return x // Mutation", "mutation-comment"),
    ("+  /* planted MUTATION */", "mutation-comment"),
    ('+  t.fail("this test fails unconditionally")', "fails-unconditionally"),
    ("+// => stays an ordinary OPERATOR token", "stays-ordinary-token-comment"),
])
def test_rule_flags_added_lines_that_name_the_defect(line, rule):
    assert X.matched_rules("--- a/f\n+++ b/f\n@@ -1 +1 @@\n" + line) == [rule]


@pytest.mark.parametrize("line", [
    "     return x  # mutation: context line, not added",
    "-    return x  # mutation: removed line",
    "+++ b/src/# mutation.py",
    "+    mutation = apply(x)",                       # code, not a comment
    "+const swallow = (orig) => orig",               # identifiers are not disclosures
    "+    return x  # plain comment",
])
def test_rule_ignores_other_lines(line):
    assert X.matched_rules("@@ -1 +1 @@\n" + line) == []


def test_rule_applies_to_deepswe_only():
    c = {"case_id": "x", "submission_text": "+ x  # mutation"}
    assert X.is_flagged({**c, "benchmark": "deepswe"}) and not X.is_flagged({**c, "benchmark": "bfcl"})


def test_flag_list_equals_rule_output_and_prereg_entry():
    cases = [c for c in map(json.loads, open(os.path.join(ROOT, "data", "cases.jsonl"))) if c["scorable"]]
    assert {c["case_id"] for c, k in zip(cases, X.check_flags(cases)) if k} == X.FLAGGED
    entry = [l for l in open(os.path.join(ROOT, "PREREG.md")) if "**2026-12-24. Self-disclosing submissions" in l]
    assert len(entry) == 1 and set(re.findall(r"cas_[0-9A-Z]{26}", entry[0])) == X.FLAGGED


def test_flags_differing_from_the_recorded_list_are_refused():
    new = {"case_id": "cas_new", "benchmark": "deepswe", "submission_text": "+ x  # mutation"}
    gone = {"case_id": sorted(X.FLAGGED)[0], "benchmark": "deepswe", "submission_text": "+ x"}
    for c in (new, gone):
        with pytest.raises(ValueError, match="self-disclosure flags differ"):
            X.check_flags([c])


def test_load_real_records_the_flags():
    import inspect
    assert "np.array(check_flags(cases), bool)" in inspect.getsource(D.load_real)


# ---------------------------------------------------------------- the exclusion

def _inputs():
    r1 = S.make(n_findings=30, cases_per_finding=3, fail_share=0.6, invalid_share=0.1, seed=3, answerable_share=0.8, models=MODELS)
    r2 = S.make(invalid_share=0.1, seed=4, base=r1, models=MODELS)
    flags = np.zeros(len(r1.case_ids), bool)
    flags[np.flatnonzero((r1.labels == "fail") & r1.answerable)[::5]] = True
    for d in (r1, r2):
        d.benchmark[:] = "bfcl"
        d.benchmark[::2] = "deepswe"
        d.benchmark[flags] = "deepswe"
        d.self_disclosing = flags.copy()
    return r1, r2, flags


def _approve(monkeypatch, tmp_path, sizes):
    f = tmp_path / "cov.json"
    f.write_text(json.dumps([{"label": RP.CONFIRMATORY_COVERAGE_LABEL, "method": "percentile", "planted_phi": 0.0,
                              "reps": 200, "cluster_sizes": sizes, "coverage": 0.95}]))
    monkeypatch.setattr(RP, "COVERAGE_FILE", str(f))


def _drop(d, flags):
    e = d.subset(~flags)
    e.self_disclosing = None
    return e


def test_flags_follow_subset_and_substitution():
    r1, _, flags = _inputs()
    assert list(r1.subset(flags).disclosing()) == [True] * int(flags.sum())
    assert list(r1.with_substitutions("glm-5.2", {}).disclosing()) == list(flags)
    r1.self_disclosing = None
    assert not r1.disclosing().any()


@pytest.mark.parametrize("pilot", [False, True])
def test_everything_before_section_6_equals_a_report_without_the_flagged_cases(monkeypatch, tmp_path, pilot):
    r1, r2, flags = _inputs()
    capped = {"glm-5.2": {c: "fail" for c in r1.case_ids[:12]}}
    _approve(monkeypatch, tmp_path, RP.fail_cluster_sizes(r1))
    got = RP.build(r1, r2, TH, capped, pilot=pilot)
    want = RP.build(_drop(r1, flags), _drop(r2, flags), TH, capped, pilot=pilot)
    RP.CI_NOTES.clear()
    def body(t):                                 # everything from section 2 on, section 6 cut out: section 9 (P1 sensitivity,
        t = t[t.index("## 2. P1"):]              # s11 2026-12-27) must not see the flagged cases either
        before, _, six = t.partition("## 6. Sensitivity")
        return before + ("## 9. " + six.split("## 9. ")[1] if "## 9. " in six else "")
    assert ("## 9. " in got) == ("## 9. " in want) == (not pilot)
    assert body(got) == body(want) and "## 6. Sensitivity" not in want
    assert f"{int(flags.sum())} DeepSWE cases whose submission text" in got


def test_section_6_uses_all_answerable_cases(monkeypatch, tmp_path):
    r1, r2, flags = _inputs()
    _approve(monkeypatch, tmp_path, RP.fail_cluster_sizes(r1))
    seen = {"p1": [], "p1_extended": [], "p2": [], "p3": []}
    for name in seen:
        real = getattr(P, name)

        def spy(ds, *a, _real=real, _name=name, **k):
            seen[_name].append(int(ds.disclosing().sum()))
            return _real(ds, *a, **k)
        monkeypatch.setattr(P, name, spy)
    text = RP.build(r1, r2, TH, pilot=False)
    n = int((flags & r1.answerable).sum())
    assert n > 0
    # the last k calls before the j of section 9 (P1 sensitivity, without the flagged cases) are section 6
    for name, k, j in (("p1", 2, 2), ("p1_extended", 2, 2), ("p2", 4, 0), ("p3", 4, 0)):
        assert seen[name][-k - j:] == [n] * k + [0] * j and set(seen[name][:-k - j]) == {0}, (name, seen[name])
    assert text.count("Sensitivity (self-disclosing cases included) — ") >= 12


def test_no_section_6_when_nothing_is_flagged(monkeypatch, tmp_path):
    r1, r2, flags = _inputs()
    for d in (r1, r2):
        d.self_disclosing = np.zeros(len(flags), bool)
    _approve(monkeypatch, tmp_path, RP.fail_cluster_sizes(r1))
    text = RP.build(r1, r2, TH, pilot=False)
    assert "## 6." not in text and "Self-disclosing" not in text


def test_coverage_gate_uses_the_primary_population(monkeypatch, tmp_path):
    r1, r2, flags = _inputs()
    everything = RP.fail_cluster_sizes(D.Dataset(**{**r1.__dict__, "self_disclosing": None}))
    assert RP.fail_cluster_sizes(r1) == RP.fail_cluster_sizes(_drop(r1, flags)) != everything
    _approve(monkeypatch, tmp_path, everything)
    with pytest.raises(PermissionError, match="were not simulated on this data's cluster sizes"):
        RP.build(r1, r2, TH, pilot=False)
