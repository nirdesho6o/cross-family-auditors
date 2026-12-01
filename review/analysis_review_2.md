<!-- Second outside review of analysis/, tests/ and scripts/ (commits since e7424ac), verbatim: final reply of Claude Code session f1b1418f-5723-4d83-8fd3-49337b454d32, 2026-12-01T13:05:02.727Z. Nothing below this comment was edited. -->

I found 12 problems. Fixes #2, #4, #5, #9, #10, #11, #13, #14 and #16 are correct, and their tests fail when I undo the fix. Two tests still pass with their fix undone (problems 4 and 5).

How I checked: whole-commit reverse patches no longer apply on HEAD, so I undid each fix by hand in a temporary worktree (since removed) and ran its test. All tests ran on synthetic data. I didn't run `test_real_raw_files_retried_cases_resolve_to_their_ok_record` or `check_run_provenance.py`, because both read the real raw files. `analysis/APPROVED_REAL_RUN` is still absent and the repo is unchanged.

1. **#3 is incomplete: the pilot check looks at the wrong data.** `report.py:200` decides pilot mode from `run1`, before the answerable filter is applied. Review #1 is still open (`data.py:150` sets every DeepSWE case to not answerable; its test is still marked as an expected failure). As a result, BFCL+DeepSWE data gets verdicts computed on BFCL answerable cases alone. On synthetic data, one non-answerable DeepSWE case was enough: the answerable data was `{'bfcl'}`, `is_pilot` returned False, and P1 decisions were printed. The pilot check should use the answerable population, and #1 needs fixing or a refusal.

2. **The raw-manifest refusal (d82c5e1) can be bypassed.** `check_raw_manifest()` hashes `results/raw*.jsonl`, but `load_real` then reads whatever path is passed as `raw=` (`data.py:146`). That file is never checked against the manifest.
   - A file outside `results/`, or one not named `raw*.jsonl`, loads freely. The test fixture works exactly this way: it reads `tmp/empty.jsonl` while checking a different, empty directory.
   - The fix is to hash the file actually read and refuse any path the manifest doesn't list.
   - Smaller gaps: nothing ties the manifest to commit a486a68, so deleting it and re-running `write_raw_manifest.py` approves changed files. The files are also hashed and read in two separate opens.

3. **The coverage simulation doesn't use BFCL's real case structure (3bde63e).** `coverage_study.py:3-4,19-25` says the simulation matches BFCL "exactly" with 8 findings of 2 cases and 3 of 1. The frozen labels give 19 answerable FAIL cases in 11 findings of sizes 1,1,1,1,1,1,1,2,3,3,4. Findings-level bootstrap coverage depends on these sizes. So the printed coverage figures and the hardcoded "~81%" first line (`report.py:203`) describe a different design.

4. **#6's test doesn't catch a revert.** I moved all-cases P1 back into section 3 and removed "Exploratory —" from its title, and `test_all_cases_labelled_exploratory` still passed. The title's parenthetical "PREREG §7 lists all-vs-answerable as exploratory" satisfies the test's `"xploratory" in line` check. The test should check which section the result is in.

5. **#8's tests don't cover the per-model and pooled tables.** I fed unfiltered `ans` to `per_model` and `pooled_pair` (`report.py:255,258`), and the #8 tests still passed. The spy only watches `pair_result` and `p1`.

6. **#7 is still open: the §11 BCa rule isn't wired up.** §11 says to re-simulate coverage at the actual BFCL+DeepSWE size and switch to BCa if percentile coverage is below 92%.
   - `coverage_study.CONFIGS` has no BFCL+DeepSWE size.
   - Nothing reads `bca_if_percentile_coverage_below`.
   - `ci_method` is a manual switch, and nothing stops a confirmatory build from running with an unvalidated method.

7. **The coverage caveat text is wrong now that it has BCa rows.** `report.py:177-181` describes the "nominal 95% findings-level percentile CI" but lists percentile and BCa rows together. It then says "Both fall short of nominal 95%", but BCa at planted phi 0.5 covers 97.5%.

8. **P3's median is wrong when one model's recall is undefined (P3 secondary added for #14).** `prereg.py:232` uses `statistics.median` on values that can include NaN. In the exclude-invalid analysis, a model can have no valid FAIL answers in a resample. The result then depends on list order: `median([nan,.5,.9,.7])` gives 0.6, while `median([.5,nan,.9,.7])` gives nan. The margin should be NaN whenever any recall is NaN.

9. **The provenance check doesn't check everything PREREG §11 says it does.**
   - **"Reasoning params sent wherever reasoning can be switched on"** is checked against each record's own `reasoning_mode`, not an independent list. A switchable model recorded as `always_on` passes.
   - **Only non-empty params are checked**, so `{"reasoning_effort": "none"}` passes (`check_run_provenance.py:50`). No negative-control test covers either case.
   - **"Model set"** is only checked as `model_id ∈ union of all §3 IDs`. A record with `model: glm-5.2` and `model_id: glm-5.3-flash` passes, so the slot-to-model mapping isn't verified.
   - **Temperature**: any non-empty `temperature_note` excuses a missing temperature. This fits §3's "where supported", but the §11 entry says "temperature 0" and doesn't mention the exemption.

10. **The test suite reads real responses, despite saying it doesn't.** `test_analysis_review.py:1-2` says "No real responses are read". But `test_real_raw_files_retried_cases_resolve_to_their_ok_record` (`:472-481`) loads `results/raw.jsonl` and `raw_rep2.jsonl`, including the parsed verdicts. It doesn't join them to labels, but a plain `pytest tests/` loads real responses before approval.

11. **#12's flag also fires where §7 agrees.** `report.py:76` adds "changes §7" to every "refuted" decision, including "point estimate ≤ 0", which §7 also refutes. It should fire only when the CI excludes 0 and 0 < estimate < 0.05.

12. **Minor:**
    - The `report.py` docstring (`:5`) still lists "all cases vs answerable" under the pre-registered secondaries.
    - `p2` has two docstrings (`prereg.py:162-163`); the second, descriptive one is a dead statement.
    - The P2 heading says "answerable, both classes" without saying the PASS side is BFCL-only. The pooled phi/kappa heading doesn't say so either.
    - 3bde63e dropped the 40- and 150-finding coverage rows from the report. The simulation still computes them, but they're no longer shown.

Commit 3bde63e otherwise lost nothing beyond items 3 and 12. P2's PASS side is BFCL-only in both the primary and the without-always-on versions, and undoing that filter makes its test fail.
