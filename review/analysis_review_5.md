<!-- Fifth outside review: revert checks of review-3 items 1-5 (commits after review/analysis_review_3.md up to 78c5894), verbatim: reply of Claude Code session d4316e68-9b67-4c12-8063-6a713a20d086, 2026-12-15T20:20:13.638Z. Nothing below this comment was edited. -->

**No problems found.** All five items' tests fail when their production-code fix is reverted:

| Item | Commit | Fix | Test that fails on revert | Failure |
|---|---|---|---|---|
| 1 | f6eac2b | Tag bypass: pin commit + sha256 in code | `test_frozen_pin_retag_refused` | Re-tagged manifest passes instead of raising PermissionError |
| 2 | c7e9247 | confirmatory_gate applies BCa rule in code | `test_confirmatory_build_refused_until_coverage_and_bca_rule` | Coverage 0.90 with percentile method builds instead of raising PermissionError |
| 3 | 5e1ef8f | changes_s7 flags undefined/absent CI | `test_refute_rule_change_flagged_in_report` | `flagged(ci_findings={lo: nan, hi: nan})` returns False instead of True |
| 4 | ed2e255 | Real-raw-files test opt-in | `test_real_raw_files_test_is_opt_in` verifies the skipif mark; reverting removes it, so the test runs unconditionally on `pytest tests/` | (process fix: verified skip decorator present vs absent) |
| 5 | 284edfa | coverage None → 'undefined' | `test_coverage_none_prints_undefined` | `None:.1%` raises TypeError |
