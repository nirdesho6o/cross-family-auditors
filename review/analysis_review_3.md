<!-- Third outside review of analysis/, tests/ and scripts/ (commits after 4a8e04b), verbatim: final reply of Claude Code session 05fc9243-76ee-4ba2-8a45-6a2bea4dcbb8, 2026-12-01T16:49:57.427Z. Nothing below this comment was edited. -->

I found one problem with the tag check, one fix that's still incomplete, and three minor ones. The other fixes are correct. I didn't actually revert each fix and re-run its test: I checked by reading each test against its fix that the test would fail on a revert, and they all would. I ran 56 tests on synthetic data and they all pass. I skipped `test_real_raw_files_retried_cases_resolve_to_their_ok_record`, which reads the real raw files. `analysis/APPROVED_REAL_RUN` is still absent.

## The data-frozen-v1 tag check can be bypassed

`manifest_at_tag()` (`analysis/data.py:103`) runs `git show data-frozen-v1:results/raw_manifest.json` and trusts whatever that name points to. Only the test `test_committed_manifest_equals_blob_at_data_frozen_v1` checks that it is a486a68, and `load_real` doesn't run that test. I tried three things in a throwaway clone (since deleted), without reading any raw file:
- **Deleting the tag:** refused. That works.
- **Re-tagging:** I edited the manifest, committed it, and ran `git tag -f -a data-frozen-v1 HEAD`. The manifest-equals-tag check then returned True, so it passes.
- **Shadowing without touching the tag:** I restored the tag to a486a68 and ran `git update-ref refs/data-frozen-v1 <new commit>`. Git looks up `refs/<name>` before `refs/tags/<name>`, so the tag-name lookup resolved to the new commit and the check returned True again. `git tag -l` still shows the right tag.

**Fix:** pin the frozen commit in `data.py`, not just in a test. Resolve the full name `refs/tags/data-frozen-v1^{commit}` and require the full SHA a486a685e0f639aced7242a77384f6c72d83b37d, or hardcode the manifest's sha256. Then re-tagging or adding a shadow ref is refused, and changing the pin shows up as an edit to the code.

## #6 is a manual flag, not the §11 BCa rule

`confirmatory_gate` (`report.py:302`) needs two things: some rows labelled `bfcl_deepswe_real`, and any truthy `th["bca_rule_applied"]`. It never compares the percentile coverage against `bca_if_percentile_coverage_below` (0.92), and never checks that `ci_method` is BCa when it should be. Your own test shows this: coverage 0.90 with the percentile method plus `bca_rule_applied: True` builds and prints verdicts.

Also, `coverage_study.configs()` still can't produce `bfcl_deepswe_real` rows, so the only way through the gate is to write them by hand. As it stands, the gate stops an accidental confirmatory build but doesn't enforce the rule.

**Fix:** decide in code. Take the `bfcl_deepswe_real` percentile row at planted phi 0; if its coverage is below the threshold, require `ci_method == "bca"`. Also check that the rows' cluster sizes match the data being analysed.

## Minor

1. **#11 edge case:** when 0 < estimate < 0.05 and the CI is undefined (or `n_boot=0`, so there is no CI), §11 refutes but §7 wouldn't. `changes_s7` returns False there (`report.py:85`), so that change goes unflagged.
2. **#10 leftover:** `test_real_raw_files_retried_cases_resolve_to_their_ok_record` still runs on a plain `pytest tests/` and parses every real raw line, responses included, before throwing them away. The docstring is now accurate, but this is still loading real responses before approval. Making it opt-in (skip unless an environment variable is set) would close it.
3. **#7 robustness:** `coverage_study` writes `coverage: None` when every repetition's CI is undefined. In that case `coverage_caveat` (`f"{r['coverage']:.1%}"`, plus the `< threshold` comparison) and `pilot_ci_notes` (`sorted`) crash. No such rows exist now.
