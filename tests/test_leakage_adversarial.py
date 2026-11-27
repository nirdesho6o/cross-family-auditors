"""The leakage test must catch planted leaks, including ones adjacent to allowlisted runs."""
import os
os.environ.setdefault("LEAK_BENCHMARKS", "bfcl")
import test_leakage as L


def runs_not_allowed(case, sub):
    _, texts = L.MATERIAL[case["case_id"]]
    bad = []
    for src, t in texts.items():
        for run in L.overlap_runs(sub, L.shingles(t)):
            if (case["case_id"], src, "submission", run) not in L.ALLOWED_RUNS:
                bad.append(run)
    return bad


def _case_with_allowlisted_submission_run():
    for a in L.ALLOW:
        if a["span"] == "submission":
            return next(c for c in L.CASES if c["case_id"] == a["case_id"]), a
    raise AssertionError("no allowlisted submission run to test against")


def test_clean_submission_passes():
    c, _ = _case_with_allowlisted_submission_run()
    assert runs_not_allowed(c, c["submission_text"]) == []


def test_planted_basis_is_caught():
    c, _ = _case_with_allowlisted_submission_run()
    _, texts = L.MATERIAL[c["case_id"]]
    planted = c["submission_text"] + "\n# note: " + texts["README.md" if "README.md" in texts else next(k for k in texts if k.endswith("README.md"))][:400]
    assert runs_not_allowed(c, planted), "README text planted in the submission was not caught"


def test_leak_adjacent_to_allowlisted_run_is_caught():
    """Label text glued onto an allowlisted run changes the run, so it must fail."""
    c, a = _case_with_allowlisted_submission_run()
    readme = next(v for k, v in L.MATERIAL[c["case_id"]][1].items() if k.endswith("README.md"))
    planted = c["submission_text"].replace(a["text"], a["text"] + " " + readme[:300], 1)
    assert runs_not_allowed(c, planted)


def test_short_basis_caught_as_identifier():
    """Bases shorter than 8 words have no shingles; they must be caught as identifiers."""
    for c in L.CASES:
        ids, _ = L.MATERIAL[c["case_id"]]
        planted = (c["submission_text"] + " " + ids["basis"]).lower()
        assert L.id_pattern(ids["basis"]).search(planted), c["case_id"]


def test_identifier_is_caught():
    c, _ = _case_with_allowlisted_submission_run()
    assert L.id_pattern(c["input_name"]).search((c["submission_text"] + " " + c["input_name"]).lower())
