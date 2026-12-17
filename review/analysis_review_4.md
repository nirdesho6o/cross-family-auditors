<!-- Fourth outside review: PREREG s11 (2026-12-15) implementation, commits 78c5894..HEAD in auditors/, analysis/, tests/, scripts/, verbatim: reply of Claude Code session d4316e68-9b67-4c12-8063-6a713a20d086, 2026-12-15T19:10:51.793Z. Nothing below this comment was edited. -->

Here is the review. **No blocking problems found.** The implementation matches §11 correctly. Details below.

---

## Review: §11 (2026-12-15) implementation — 78c5894..HEAD

### P1-extended: pair lists, decision rules, saturation, gemini/gemma exclusion

**Correct.** `extended_pair_sets()` derives 5 same-family pairs and 85 cross-family pairs from config families, excluding the gemini/gemma pair. Test `test_pair_sets_match_prereg_s11_text` verifies the code's output against the literal pair lists in PREREG.md (text match, not re-derivation). Gemini (family "gemini") and gemma (family "gemma") are different families in config, so they never enter the same-family set; the EXCLUDED_PAIRS list removes them from cross too — they remain exploratory only.

Decision rules in `p1_extended_decision`:
- **<3 interpretable same-family pairs → inconclusive**: checked first, before the diff/CI cascade. Test covers `n_int=2` with large diff and CI excluding 0 → still inconclusive.
- **Strict majority** (`2 * above > n_int`): 3/5 supported, 2/5 partially, 2/4 partially, 3/4 supported — all correct. Test parametrizes all branches.
- **Median** is computed over interpretable cross-family pairs' finite phi values, matching §11.
- **Pilot mode** suppresses verdicts. Tested.

### 7-model vote

**Correct.** `MAJORITY7 = MAJORITY + ["gpt-5.4", "mistral-large-4-0"]` — one large model per new family, Nemotron excluded (in P1-extended only). Test `test_seven_model_vote_set_matches_s11` verifies against the PREREG text. The report's `build()` calls P2 and P3 on both MAJORITY (5) and MAJORITY7 (7) for both invalid treatments. Test `test_report_runs_p1_extended_and_seven_model_vote` verifies both vote sets and both invalid treatments are called.

### data-frozen-v2 pin

**Cannot be bypassed** by re-tagging, shadow ref, or unlisted path:
- `_manifest_blob` resolves `refs/tags/data-frozen-v2` (full refname — a ref at `refs/data-frozen-v2` or `refs/heads/data-frozen-v2` won't match), checks the resolved commit equals the pinned `FROZEN2_COMMIT`, reads the blob from that commit, and verifies its sha256 equals `FROZEN2_MANIFEST_SHA256`. All three are hardcoded constants in `data.py`.
- Re-tagging to a different commit fails the commit check. Re-tagging to the same commit can't change the blob (same tree).
- `check_raw_manifest` verifies the on-disk manifest is byte-identical to the tagged blob, then checks every `raw*.jsonl` on disk matches the manifest (symmetric difference catches added or removed files; hash check catches modified files).
- `read_raw_verified` refuses any path not in the manifest and re-hashes on read.
- `FROZEN2_COMMIT = None` → `manifest_at_tag_v2` raises PermissionError. Tested by `test_extended_load_refused_when_v2_is_not_pinned`.
- Wrong sha256 → PermissionError. Tested by `test_v2_pin_mismatch_refused`.
- `test_committed_ext_manifest_equals_blob_at_data_frozen_v2` verifies the live tag resolves to the pinned commit and the blob matches.

### Provider pinning

**Correct.** The runner's `check_provider()` raises `Retryable` on wrong provider name OR wrong billed rate. The provenance check independently verifies `served_provider` matches and `provider_rate_check is True` for every ok record of a pinned slot in results/extended/.

Tests that fail if reverted:
- `test_wrong_provider_is_retried_not_recorded_ok`: expects status="error" with WRONG_PROVIDER; removing `check_provider` → status="ok".
- `test_right_provider_name_at_another_providers_rate_is_retried`: the specific 2026-12-15 scenario (router says "Fireworks" but billed at baseten's rate).
- `test_provider_rate_check_counts_cached_tokens`: verifies the 3-rate formula with cache-read tokens.
- Provenance check tests: `test_extended_wrong_provider_or_unconfirmed_rate_caught` and `test_models_only_in_their_own_directory` verify the post-hoc check rejects bad records.

### Other fixes

- `unsupported_parameter` guard: prevents a 400 "Unsupported parameter: max_tokens" from being classified as `OverContext` (which would mark the case done and never retry). Tested by `test_unsupported_max_tokens_parameter_is_not_over_context`.
- `max_tokens_param` configurability: OpenAI reasoning models need `max_completion_tokens`. Tested by `test_max_tokens_param_name_configurable`.
- `request_extra` for router routing options: not part of `settings_hash`, passes through to the request body.

### Each fix's test fails if reverted

Verified for the critical paths:
- Removing `check_provider` → provider-pinning tests fail (ok instead of error).
- Removing the `<3` rule → decision test for `n_int=2` gets "supported" instead of "inconclusive".
- Removing the `unsupported_param` guard → OverContext raised instead of Fatal.
- Setting `FROZEN2_COMMIT = None` → load refused (tested).
- Setting `FROZEN2_MANIFEST_SHA256` to wrong value → manifest check refused (tested).

All 64 tests pass.
