"""PREREG s11 2026-12-19 (confirmatory path): main() builds a confirmatory report only when BFCL and DeepSWE are both
loaded and every loaded case has an answerability label; anything else, BFCL alone included, stays a pilot. The
existing gates still apply. Synthetic data only: D.load_real is replaced."""
import json
import os
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from analysis import data as D, report as RP, synthetic as S  # noqa: E402

FAM = RP.model_families()


def _ds(benchmarks=("bfcl", "deepswe"), label="yes"):
    ds = S.make_difficulty(FAM, n_findings=8, seed=3)
    n = len(ds.case_ids)
    ds.benchmark = np.array([benchmarks[i * len(benchmarks) // n] for i in range(n)])
    ds.answer_label = np.array([label] * n, object)
    return ds


def test_stage_bfcl_only_is_pilot():
    assert RP.stage(_ds(("bfcl",))) == "pilot"


def test_stage_bfcl_and_deepswe_labelled_is_confirmatory():
    for lab in ("yes", "borderline", "no"):
        assert RP.stage(_ds(label=lab)) == "confirmatory"


def test_stage_pilot_if_any_loaded_case_is_unlabelled():
    ds = _ds()
    ds.answer_label[-1] = None
    assert RP.stage(ds) == "pilot"
    ds = _ds()
    ds.answer_label = None                      # no labels recorded at all
    assert RP.stage(ds) == "pilot"
    ds = _ds()
    ds.answer_label[0] = "maybe"                # not an answerability label
    assert RP.stage(ds) == "pilot"


def test_stage_pilot_if_deepswe_cases_have_no_responses():
    """DeepSWE cases listed but their responses not in the loaded raw files: DeepSWE is not loaded."""
    ds = _ds()
    dsw = ds.benchmark == "deepswe"
    for m in ds.verdicts:
        ds.verdicts[m][dsw] = None
    assert RP.stage(ds) == "pilot"
    ds = _ds()
    ds.verdicts["gpt-5.4"][ds.benchmark == "deepswe"] = None     # one model missing on every DeepSWE case
    assert RP.stage(ds) == "pilot"


def _run_main(monkeypatch, tmp_path, ds, argv, build=None):
    calls = []

    def fake_load(benchmarks=("bfcl",), **kw):
        calls.append(tuple(benchmarks))
        return ds

    monkeypatch.setattr(D, "load_real", fake_load)
    seen = {}
    if build is None:
        def build(r1, r2, th, capped=None, pilot=True, old_route=None, ultra_fill=None):
            seen["pilot"] = pilot
            return "report\n"
    monkeypatch.setattr(RP, "build", build)
    monkeypatch.setattr(sys, "argv", ["report", "--real", "--out", str(tmp_path / "r.md"), *argv])
    RP.main()
    return calls, seen


def test_main_bfcl_only_builds_a_pilot(monkeypatch, tmp_path):
    calls, seen = _run_main(monkeypatch, tmp_path, _ds(("bfcl",)), [])
    assert calls[:2] == [("bfcl",), ("bfcl",)] and seen["pilot"] is True


def test_main_bfcl_and_deepswe_labelled_builds_confirmatory(monkeypatch, tmp_path):
    calls, seen = _run_main(monkeypatch, tmp_path, _ds(), ["--benchmarks", "bfcl,deepswe"])
    assert calls[:2] == [("bfcl", "deepswe"), ("bfcl", "deepswe")] and seen["pilot"] is False


def test_main_unlabelled_case_stays_pilot(monkeypatch, tmp_path):
    ds = _ds()
    ds.answer_label[3] = None
    _, seen = _run_main(monkeypatch, tmp_path, ds, ["--benchmarks", "bfcl,deepswe"])
    assert seen["pilot"] is True


def _coverage(tmp_path, monkeypatch, ds, coverage):
    f = tmp_path / "cov.json"
    f.write_text(json.dumps([{"label": RP.CONFIRMATORY_COVERAGE_LABEL, "method": "percentile", "planted_phi": 0.0,
                              "reps": 200, "cluster_sizes": RP.fail_cluster_sizes(ds), "coverage": coverage}]))
    monkeypatch.setattr(RP, "COVERAGE_FILE", str(f))


def test_main_confirmatory_still_passes_the_coverage_gate(monkeypatch, tmp_path):
    """The real build (not replaced): without coverage simulated at this size, the confirmatory build is refused."""
    ds = _ds()
    f = tmp_path / "cov.json"
    f.write_text("[]")
    monkeypatch.setattr(RP, "COVERAGE_FILE", str(f))
    with pytest.raises(PermissionError, match="coverage at the real BFCL\\+DeepSWE size has not been simulated"):
        _run_main(monkeypatch, tmp_path, ds, ["--benchmarks", "bfcl,deepswe"], build=RP.build)


def test_main_confirmatory_still_obeys_the_bca_rule(monkeypatch, tmp_path):
    ds = _ds()
    _coverage(tmp_path, monkeypatch, ds, 0.85)                  # below bca_if_percentile_coverage_below (0.92)
    th = json.load(open(os.path.join(ROOT, "analysis", "thresholds.json")))
    if th.get("ci_method") == "bca":
        pytest.skip("thresholds already use BCa")
    with pytest.raises(PermissionError, match="requires ci_method 'bca'"):
        _run_main(monkeypatch, tmp_path, ds, ["--benchmarks", "bfcl,deepswe"], build=RP.build)


def test_load_real_records_answerability_labels():
    """load_real fills answer_label from data/answerability_final.jsonl (source checked, no real data read)."""
    import inspect
    src = inspect.getsource(D.load_real)
    assert "np.array([ans.get(c[\"case_id\"]) for c in cases], object)" in src
    ds = _ds()
    sub = ds.subset(np.arange(len(ds.case_ids)) < 4)
    assert list(sub.answer_label) == ["yes"] * 4
    assert list(ds.with_substitutions("gpt-5.4", {}).answer_label) == list(ds.answer_label)
