At BFCL size the nominal 95% CI covers only ~80% under no correlation (percentile CI; 200 simulated datasets, analysis/coverage_study.py); these results are descriptive and are not evidence for or against P1.

# Cross-family auditor error correlation: analysis report

Thresholds: `{"saturation_min_errors": 5, "n_boot": 10000, "seed": 20261126, "p1_expected_difference": 0.15, "p1_refute_point_threshold": 0.05, "p2_max_fraction_of_independent_gain": 0.5, "p3_min_margin": 0.1, "pilot_no_verdicts": true, "bca_if_percentile_coverage_below": 0.92, "ci_method": "percentile"}`

> **BFCL only: descriptive pilot (PREREG §6 and §11, 2026-11-26).** Estimates and intervals only; no supported/refuted verdicts. Verdicts are issued only on BFCL + DeepSWE.

> Simulated coverage of nominal 95% findings-level bootstrap CIs for phi (percentile and BCa) at BFCL's real answerable FAIL size (19 cases, 11 findings; error rate 0.3 assumed; 200 synthetic datasets per row, analysis/coverage_study.py): percentile (planted phi 0.5): 89.0% (mean width 0.79); percentile (planted phi 0.0): 80.0% (mean width 0.80); BCa (planted phi 0.5): 91.5% (mean width 0.81); BCa (planted phi 0.0): 80.5% (mean width 0.82). The CIs in this report use the percentile method. Below the PREREG §11 threshold of 92%: percentile (planted phi 0.5), percentile (planted phi 0.0), BCa (planted phi 0.5), BCa (planted phi 0.0). At or above it: none. Coverage was simulated only for phi, so other intervals carry no coverage figure. For comparison, at larger synthetic sizes: 40-finding design (36 findings, ~76 cases in the FAIL class), percentile (planted phi 0.5): 91.5%; 40-finding design (36 findings, ~76 cases in the FAIL class), percentile (planted phi 0.0): 92.5%; 40-finding design (36 findings, ~76 cases in the FAIL class), BCa (planted phi 0.5): 92.5%; 40-finding design (36 findings, ~76 cases in the FAIL class), BCa (planted phi 0.0): 93.0%; 150-finding design (139 findings, ~279 cases in the FAIL class), percentile (planted phi 0.5): 94.0%; 150-finding design (139 findings, ~279 cases in the FAIL class), percentile (planted phi 0.0): 96.0%; 150-finding design (139 findings, ~279 cases in the FAIL class), BCa (planted phi 0.5): 95.0%; 150-finding design (139 findings, ~279 cases in the FAIL class), BCa (planted phi 0.0): 96.0%.

> **P1 refutation rule changed after data collection (before accuracy).** PREREG §7 refutes P1 if the difference is ≤ 0, or if the CI includes 0 while the point estimate is below the threshold. §11 (2026-11-26) refutes on the point estimate alone (≤ 0 or < 0.05), whatever the CI. This report applies §11.

Interpretation choices the PREREG text leaves open (applied below):

- `p1_cross_pairs`: cross-family pairs = the 10 pairs among the majority-vote set
- `p1_cross_mean`: cross-family mean excludes pairs failing the saturation rule (listed); the inclusive mean is also reported. Which pairs pass is decided on the full data and held fixed in the bootstrap (builder's reading)
- `p1_median_test`: median comparisons use point estimates; the median is over the cross pairs in the (exclusive) mean (builder's reading)
- `p1_categories`: saturation fails for a same-family pair -> inconclusive; point estimate <= 0 or < 0.05 -> refuted; CI excludes 0 and both same pairs > median -> supported; CI excludes 0 and exactly one -> partially supported; CI includes 0 (estimate >= 0.05) -> inconclusive; CI excludes 0 and neither -> not supported
- `pilot`: BFCL alone is a descriptive pilot: no verdicts are issued
- `p2_invalid_vote`: primary: an invalid answer is a vote for the wrong verdict; cases where a majority-set model has no response are dropped. Exclude-invalid secondary: majority over the valid votes; ties are dropped and counted (approved by the author 2026-11-26)
- `p2_independence`: the independence prediction (c) uses the same voting rule as the observed vote: per case, a majority of that case's valid voters, ties dropped, given each model's per-class accuracy on its valid answers (author decision, review #13)
- `p2_decision`: supported if a-b <= 0.5*(c-b) and the observed-gain CI upper bound < c-b; refuted if that upper bound >= c-b; otherwise inconclusive (c-b is the point estimate)
- `p2_pass_side`: P2's PASS side uses BFCL PASS cases only (DESIGN 7.4 excludes DeepSWE PASS); the version including DeepSWE PASS cases is reported as exploratory (builder's reading, PREREG section 11, 2026-11-27)
- `p3_recall`: FAIL-class recall = 1 - FAIL-class error rate (invalid = error in the primary analysis)
- `common_cases`: each comparison (a P1 result, P3, P2) uses only the cases every model in it answered (DESIGN section 9); an invalid answer counts as answered. Within that set, the exclude-invalid analysis drops invalid answers pair by pair. n is reported per comparison
- `cross_undefined_in_resample`: in a bootstrap resample, a cross-family pair whose phi is undefined is left out of that resample's cross mean; for each result the share of resamples in which each cross pair was undefined is reported (findings-level bootstrap)
- `undefined_phi`: phi is undefined when a model's errors are constant on the cases; such resamples are dropped from the CI and their share is reported

## 1. Completion

| model | pass | n | answered | valid | invalid | no response |
|---|---|---|---|---|---|---|
| glm-5.2 | run 1 | 44 | 44 | 38 | 6 | 0 |
| glm-5.3-flash | run 1 | 44 | 44 | 38 | 6 | 0 |
| qwen3.5-397b | run 1 | 44 | 44 | 43 | 1 | 0 |
| qwen3.8-27b | run 1 | 44 | 44 | 44 | 0 | 0 |
| deepseek-v4-flash | run 1 | 44 | 44 | 38 | 6 | 0 |
| gemini-3.5-flash | run 1 | 44 | 44 | 44 | 0 | 0 |
| gemma-4-31b-it | run 1 | 44 | 44 | 44 | 0 | 0 |
| muse-spark-1.3 | run 1 | 44 | 44 | 44 | 0 | 0 |
| gpt-5.4 | run 1 | 44 | 44 | 44 | 0 | 0 |
| gpt-5.4-mini | run 1 | 44 | 44 | 43 | 1 | 0 |
| mistral-large-4-0 | run 1 | 44 | 44 | 42 | 2 | 0 |
| mistral-small-2603 | run 1 | 44 | 44 | 44 | 0 | 0 |
| nemotron-3-ultra | run 1 | 44 | 44 | 44 | 0 | 0 |
| nemotron-3-super | run 1 | 44 | 44 | 44 | 0 | 0 |
| glm-5.2 | replicate 2 | 44 | 44 | 38 | 6 | 0 |
| glm-5.3-flash | replicate 2 | 44 | 44 | 37 | 7 | 0 |
| qwen3.5-397b | replicate 2 | 44 | 44 | 44 | 0 | 0 |
| qwen3.8-27b | replicate 2 | 44 | 44 | 44 | 0 | 0 |
| deepseek-v4-flash | replicate 2 | 44 | 44 | 32 | 12 | 0 |
| gemini-3.5-flash | replicate 2 | 44 | 44 | 44 | 0 | 0 |
| gemma-4-31b-it | replicate 2 | 44 | 44 | 44 | 0 | 0 |
| muse-spark-1.3 | replicate 2 | 44 | 44 | 44 | 0 | 0 |
| gpt-5.4 | replicate 2 | 44 | 44 | 44 | 0 | 0 |
| gpt-5.4-mini | replicate 2 | 44 | 44 | 40 | 4 | 0 |
| mistral-large-4-0 | replicate 2 | 44 | 44 | 44 | 0 | 0 |
| mistral-small-2603 | replicate 2 | 44 | 44 | 44 | 0 | 0 |
| nemotron-3-ultra | replicate 2 | 44 | 44 | 44 | 0 | 0 |
| nemotron-3-super | replicate 2 | 44 | 44 | 44 | 0 | 0 |

## 2. P1 (primary, as pre-registered)

Always-FAIL baseline (answerable): accuracy 0.559, balanced accuracy 0.500, n = 34.

**P1 — FAIL class, answerable cases, invalid = error** — decision: **no verdict (descriptive pilot)** (BFCL alone is a descriptive pilot (PREREG section 11)).

FAIL class: 19 cases that all 7 models in the comparison answered (0 dropped as unanswered by at least one), 11 findings. Difference (mean same-family phi − mean cross-family phi) = undefined, findings-level 95% CI n/a; case-level CI n/a. Mean same = undefined; mean cross = undefined over 0/10 defined pairs; median cross = undefined. Inclusive version (all cross pairs): difference undefined, CI [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)].

Cross-family pairs failing the saturation rule (excluded from the mean): [['glm-5.2', 'qwen3.5-397b'], ['glm-5.2', 'deepseek-v4-flash'], ['glm-5.2', 'gemini-3.5-flash'], ['glm-5.2', 'muse-spark-1.3'], ['qwen3.5-397b', 'deepseek-v4-flash'], ['qwen3.5-397b', 'gemini-3.5-flash'], ['qwen3.5-397b', 'muse-spark-1.3'], ['deepseek-v4-flash', 'gemini-3.5-flash'], ['deepseek-v4-flash', 'muse-spark-1.3'], ['gemini-3.5-flash', 'muse-spark-1.3']].

| pair | type | n | errors a/b | phi | kappa | findings CI | case CI | shuffled null mean [band] | saturation |
|---|---|---|---|---|---|---|---|---|---|
| glm-5.2 / glm-5.3-flash | same | 19 | 3/2 | 0.322 | 0.313 | [-0.169, 0.862] (13% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.160, 1.000] (14% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.001 (band -0.149 to 0.322) | NOT interpretable |
| qwen3.5-397b / qwen3.8-27b | same | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / qwen3.5-397b | cross | 19 | 3/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / deepseek-v4-flash | cross | 19 | 3/6 | 0.327 | 0.296 | [-0.218, 0.829] (3% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.180, 0.760] (3% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.004 (band -0.294 to 0.327) | NOT interpretable |
| glm-5.2 / gemini-3.5-flash | cross | 19 | 3/1 | -0.102 | -0.086 | [-0.277, -0.056] (37% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.233, -0.056] (38% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.000 (band -0.102 to 0.544) | NOT interpretable |
| glm-5.2 / muse-spark-1.3 | cross | 19 | 3/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / deepseek-v4-flash | cross | 19 | 0/6 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / gemini-3.5-flash | cross | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / muse-spark-1.3 | cross | 19 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| deepseek-v4-flash / gemini-3.5-flash | cross | 19 | 6/1 | -0.160 | -0.099 | [-0.333, -0.113] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.351, -0.102] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.004 (band -0.160 to 0.347) | NOT interpretable |
| deepseek-v4-flash / muse-spark-1.3 | cross | 19 | 6/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| gemini-3.5-flash / muse-spark-1.3 | cross | 19 | 1/0 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |

## 3. Pre-registered secondaries

**P1 — invalid answers excluded** — decision: **no verdict (descriptive pilot)** (BFCL alone is a descriptive pilot (PREREG section 11)).

FAIL class: 19 cases that all 7 models in the comparison answered (0 dropped as unanswered by at least one), 11 findings. Difference (mean same-family phi − mean cross-family phi) = undefined, findings-level 95% CI n/a; case-level CI n/a. Mean same = undefined; mean cross = undefined over 0/10 defined pairs; median cross = undefined. Inclusive version (all cross pairs): difference undefined, CI [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)].

Cross-family pairs failing the saturation rule (excluded from the mean): [['glm-5.2', 'qwen3.5-397b'], ['glm-5.2', 'deepseek-v4-flash'], ['glm-5.2', 'gemini-3.5-flash'], ['glm-5.2', 'muse-spark-1.3'], ['qwen3.5-397b', 'deepseek-v4-flash'], ['qwen3.5-397b', 'gemini-3.5-flash'], ['qwen3.5-397b', 'muse-spark-1.3'], ['deepseek-v4-flash', 'gemini-3.5-flash'], ['deepseek-v4-flash', 'muse-spark-1.3'], ['gemini-3.5-flash', 'muse-spark-1.3']].

| pair | type | n | errors a/b | phi | kappa | findings CI | case CI | shuffled null mean [band] | saturation |
|---|---|---|---|---|---|---|---|---|---|
| glm-5.2 / glm-5.3-flash | same | 16 | 0/1 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (16 cases, 9 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (16 cases, 9 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / qwen3.8-27b | same | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / qwen3.5-397b | cross | 16 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [coverage not simulated for this design (16 cases, 9 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (16 cases, 9 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / deepseek-v4-flash | cross | 12 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [coverage not simulated for this design (12 cases, 9 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (12 cases, 9 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / gemini-3.5-flash | cross | 16 | 0/1 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (16 cases, 9 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (16 cases, 9 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / muse-spark-1.3 | cross | 16 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [coverage not simulated for this design (16 cases, 9 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (16 cases, 9 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / deepseek-v4-flash | cross | 15 | 0/2 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 11 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / gemini-3.5-flash | cross | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / muse-spark-1.3 | cross | 19 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| deepseek-v4-flash / gemini-3.5-flash | cross | 15 | 2/1 | -0.105 | -0.098 | [-0.258, -0.069] (43% undefined) [coverage not simulated for this design (15 cases, 11 findings)] | [-0.258, -0.062] (44% undefined) [coverage not simulated for this design (15 cases, 11 findings)] | 0.000 (band -0.105 to 0.681) | NOT interpretable |
| deepseek-v4-flash / muse-spark-1.3 | cross | 15 | 2/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 11 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| gemini-3.5-flash / muse-spark-1.3 | cross | 19 | 1/0 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |

**P1-extended (PREREG §11 2026-12-15) — FAIL class, answerable cases, invalid = error** — decision: **no verdict (descriptive pilot)** (BFCL alone is a descriptive pilot (PREREG section 11)).

FAIL class: 19 cases that all 14 models answered (0 dropped), 11 findings. Interpretable same-family pairs: 0 of 5; interpretable cross-family pairs: 1 of 85. Difference = undefined, findings-level 95% CI n/a; case-level CI n/a. Mean same = undefined; mean cross = 0.365; median cross = 0.365.

| same-family pair | n | errors a/b | phi | kappa | saturation | above median cross |
|---|---|---|---|---|---|---|
| glm-5.2 / glm-5.3-flash | 19 | 3/2 | 0.322 | 0.313 | NOT interpretable | n/a |
| qwen3.5-397b / qwen3.8-27b | 19 | 0/1 | undefined | -0.000 | NOT interpretable | n/a |
| gpt-5.4 / gpt-5.4-mini | 19 | 1/1 | -0.056 | -0.056 | NOT interpretable | n/a |
| mistral-large-4-0 / mistral-small-2603 | 19 | 3/5 | 0.397 | 0.377 | NOT interpretable | n/a |
| nemotron-3-ultra / nemotron-3-super | 19 | 1/1 | -0.056 | -0.056 | NOT interpretable | n/a |

Cross-family pairs not interpretable (left out of the cross mean and median): glm-5.2 / qwen3.5-397b, glm-5.2 / qwen3.8-27b, glm-5.2 / deepseek-v4-flash, glm-5.2 / gemini-3.5-flash, glm-5.2 / gemma-4-31b-it, glm-5.2 / muse-spark-1.3, glm-5.2 / gpt-5.4, glm-5.2 / gpt-5.4-mini, glm-5.2 / mistral-large-4-0, glm-5.2 / mistral-small-2603, glm-5.2 / nemotron-3-ultra, glm-5.2 / nemotron-3-super, glm-5.3-flash / qwen3.5-397b, glm-5.3-flash / qwen3.8-27b, glm-5.3-flash / deepseek-v4-flash, glm-5.3-flash / gemini-3.5-flash, glm-5.3-flash / gemma-4-31b-it, glm-5.3-flash / muse-spark-1.3, glm-5.3-flash / gpt-5.4, glm-5.3-flash / gpt-5.4-mini, glm-5.3-flash / mistral-large-4-0, glm-5.3-flash / mistral-small-2603, glm-5.3-flash / nemotron-3-ultra, glm-5.3-flash / nemotron-3-super, qwen3.5-397b / deepseek-v4-flash, qwen3.5-397b / gemini-3.5-flash, qwen3.5-397b / gemma-4-31b-it, qwen3.5-397b / muse-spark-1.3, qwen3.5-397b / gpt-5.4, qwen3.5-397b / gpt-5.4-mini, qwen3.5-397b / mistral-large-4-0, qwen3.5-397b / mistral-small-2603, qwen3.5-397b / nemotron-3-ultra, qwen3.5-397b / nemotron-3-super, qwen3.8-27b / deepseek-v4-flash, qwen3.8-27b / gemini-3.5-flash, qwen3.8-27b / gemma-4-31b-it, qwen3.8-27b / muse-spark-1.3, qwen3.8-27b / gpt-5.4, qwen3.8-27b / gpt-5.4-mini, qwen3.8-27b / mistral-large-4-0, qwen3.8-27b / mistral-small-2603, qwen3.8-27b / nemotron-3-ultra, qwen3.8-27b / nemotron-3-super, deepseek-v4-flash / gemini-3.5-flash, deepseek-v4-flash / gemma-4-31b-it, deepseek-v4-flash / muse-spark-1.3, deepseek-v4-flash / gpt-5.4, deepseek-v4-flash / gpt-5.4-mini, deepseek-v4-flash / mistral-large-4-0, deepseek-v4-flash / nemotron-3-ultra, deepseek-v4-flash / nemotron-3-super, gemini-3.5-flash / muse-spark-1.3, gemini-3.5-flash / gpt-5.4, gemini-3.5-flash / gpt-5.4-mini, gemini-3.5-flash / mistral-large-4-0, gemini-3.5-flash / mistral-small-2603, gemini-3.5-flash / nemotron-3-ultra, gemini-3.5-flash / nemotron-3-super, gemma-4-31b-it / muse-spark-1.3, gemma-4-31b-it / gpt-5.4, gemma-4-31b-it / gpt-5.4-mini, gemma-4-31b-it / mistral-large-4-0, gemma-4-31b-it / mistral-small-2603, gemma-4-31b-it / nemotron-3-ultra, gemma-4-31b-it / nemotron-3-super, muse-spark-1.3 / gpt-5.4, muse-spark-1.3 / gpt-5.4-mini, muse-spark-1.3 / mistral-large-4-0, muse-spark-1.3 / mistral-small-2603, muse-spark-1.3 / nemotron-3-ultra, muse-spark-1.3 / nemotron-3-super, gpt-5.4 / mistral-large-4-0, gpt-5.4 / mistral-small-2603, gpt-5.4 / nemotron-3-ultra, gpt-5.4 / nemotron-3-super, gpt-5.4-mini / mistral-large-4-0, gpt-5.4-mini / mistral-small-2603, gpt-5.4-mini / nemotron-3-ultra, gpt-5.4-mini / nemotron-3-super, mistral-large-4-0 / nemotron-3-ultra, mistral-large-4-0 / nemotron-3-super, mistral-small-2603 / nemotron-3-ultra, mistral-small-2603 / nemotron-3-super.

**P1-extended (PREREG §11 2026-12-15) — FAIL class, answerable cases, invalid excluded** — decision: **no verdict (descriptive pilot)** (BFCL alone is a descriptive pilot (PREREG section 11)).

FAIL class: 19 cases that all 14 models answered (0 dropped), 11 findings. Interpretable same-family pairs: 0 of 5; interpretable cross-family pairs: 0 of 85. Difference = undefined, findings-level 95% CI n/a; case-level CI n/a. Mean same = undefined; mean cross = undefined; median cross = undefined.

| same-family pair | n | errors a/b | phi | kappa | saturation | above median cross |
|---|---|---|---|---|---|---|
| glm-5.2 / glm-5.3-flash | 16 | 0/1 | undefined | 0.000 | NOT interpretable | n/a |
| qwen3.5-397b / qwen3.8-27b | 19 | 0/1 | undefined | -0.000 | NOT interpretable | n/a |
| gpt-5.4 / gpt-5.4-mini | 18 | 1/0 | undefined | 0.000 | NOT interpretable | n/a |
| mistral-large-4-0 / mistral-small-2603 | 18 | 2/5 | 0.570 | 0.491 | NOT interpretable | n/a |
| nemotron-3-ultra / nemotron-3-super | 19 | 1/1 | -0.056 | -0.056 | NOT interpretable | n/a |

Cross-family pairs not interpretable (left out of the cross mean and median): glm-5.2 / qwen3.5-397b, glm-5.2 / qwen3.8-27b, glm-5.2 / deepseek-v4-flash, glm-5.2 / gemini-3.5-flash, glm-5.2 / gemma-4-31b-it, glm-5.2 / muse-spark-1.3, glm-5.2 / gpt-5.4, glm-5.2 / gpt-5.4-mini, glm-5.2 / mistral-large-4-0, glm-5.2 / mistral-small-2603, glm-5.2 / nemotron-3-ultra, glm-5.2 / nemotron-3-super, glm-5.3-flash / qwen3.5-397b, glm-5.3-flash / qwen3.8-27b, glm-5.3-flash / deepseek-v4-flash, glm-5.3-flash / gemini-3.5-flash, glm-5.3-flash / gemma-4-31b-it, glm-5.3-flash / muse-spark-1.3, glm-5.3-flash / gpt-5.4, glm-5.3-flash / gpt-5.4-mini, glm-5.3-flash / mistral-large-4-0, glm-5.3-flash / mistral-small-2603, glm-5.3-flash / nemotron-3-ultra, glm-5.3-flash / nemotron-3-super, qwen3.5-397b / deepseek-v4-flash, qwen3.5-397b / gemini-3.5-flash, qwen3.5-397b / gemma-4-31b-it, qwen3.5-397b / muse-spark-1.3, qwen3.5-397b / gpt-5.4, qwen3.5-397b / gpt-5.4-mini, qwen3.5-397b / mistral-large-4-0, qwen3.5-397b / mistral-small-2603, qwen3.5-397b / nemotron-3-ultra, qwen3.5-397b / nemotron-3-super, qwen3.8-27b / deepseek-v4-flash, qwen3.8-27b / gemini-3.5-flash, qwen3.8-27b / gemma-4-31b-it, qwen3.8-27b / muse-spark-1.3, qwen3.8-27b / gpt-5.4, qwen3.8-27b / gpt-5.4-mini, qwen3.8-27b / mistral-large-4-0, qwen3.8-27b / mistral-small-2603, qwen3.8-27b / nemotron-3-ultra, qwen3.8-27b / nemotron-3-super, deepseek-v4-flash / gemini-3.5-flash, deepseek-v4-flash / gemma-4-31b-it, deepseek-v4-flash / muse-spark-1.3, deepseek-v4-flash / gpt-5.4, deepseek-v4-flash / gpt-5.4-mini, deepseek-v4-flash / mistral-large-4-0, deepseek-v4-flash / mistral-small-2603, deepseek-v4-flash / nemotron-3-ultra, deepseek-v4-flash / nemotron-3-super, gemini-3.5-flash / muse-spark-1.3, gemini-3.5-flash / gpt-5.4, gemini-3.5-flash / gpt-5.4-mini, gemini-3.5-flash / mistral-large-4-0, gemini-3.5-flash / mistral-small-2603, gemini-3.5-flash / nemotron-3-ultra, gemini-3.5-flash / nemotron-3-super, gemma-4-31b-it / muse-spark-1.3, gemma-4-31b-it / gpt-5.4, gemma-4-31b-it / gpt-5.4-mini, gemma-4-31b-it / mistral-large-4-0, gemma-4-31b-it / mistral-small-2603, gemma-4-31b-it / nemotron-3-ultra, gemma-4-31b-it / nemotron-3-super, muse-spark-1.3 / gpt-5.4, muse-spark-1.3 / gpt-5.4-mini, muse-spark-1.3 / mistral-large-4-0, muse-spark-1.3 / mistral-small-2603, muse-spark-1.3 / nemotron-3-ultra, muse-spark-1.3 / nemotron-3-super, gpt-5.4 / mistral-large-4-0, gpt-5.4 / mistral-small-2603, gpt-5.4 / nemotron-3-ultra, gpt-5.4 / nemotron-3-super, gpt-5.4-mini / mistral-large-4-0, gpt-5.4-mini / mistral-small-2603, gpt-5.4-mini / nemotron-3-ultra, gpt-5.4-mini / nemotron-3-super, mistral-large-4-0 / nemotron-3-ultra, mistral-large-4-0 / nemotron-3-super, mistral-small-2603 / nemotron-3-ultra, mistral-small-2603 / nemotron-3-super.

## 4. P2 and P3

**P2 (primary: invalid = wrong vote)** (answerable, both classes; PASS side BFCL only; 34 cases, 16 findings, 0 dropped for missing responses, 0 ties dropped): majority BA (a) = 1.000; best single (b) = 1.000 (muse-spark-1.3); independence-predicted majority BA (c) = 0.998. Observed gain a−b = 0.000 (findings-level CI [0.000, 0.000] [coverage not simulated for this design (34 cases, 16 findings)]; case-level CI [0.000, 0.000] [coverage not simulated for this design (34 cases, 16 findings)]); independence gain c−b = -0.002. no verdict (descriptive pilot).

Errors FAIL/PASS class per model: glm-5.2 3/1 (invalid 4); qwen3.5-397b 0/2 (invalid 1); deepseek-v4-flash 6/2 (invalid 6); gemini-3.5-flash 1/0 (invalid 0); muse-spark-1.3 0/0 (invalid 0).

**P2 (secondary: invalid excluded; ties dropped)** (answerable, both classes; PASS side BFCL only; 34 cases, 16 findings, 0 dropped for missing responses, 0 ties dropped): majority BA (a) = 1.000; best single (b) = 1.000 (glm-5.2); independence-predicted majority BA (c) = 1.000. Observed gain a−b = 0.000 (findings-level CI [0.000, 0.000] (0% undefined) [coverage not simulated for this design (34 cases, 16 findings)]; case-level CI [0.000, 0.000] [coverage not simulated for this design (34 cases, 16 findings)]); independence gain c−b = 0.000. no verdict (descriptive pilot).

Errors FAIL/PASS class per model: glm-5.2 0/0 (invalid 4); qwen3.5-397b 0/1 (invalid 1); deepseek-v4-flash 2/0 (invalid 6); gemini-3.5-flash 1/0 (invalid 0); muse-spark-1.3 0/0 (invalid 0).

**P3 (primary: invalid = error)** (FAIL class, answerable; 19 cases every model in it answered, 0 dropped; 11 findings): glm-5.2 recall − median recall of the other majority models = -0.132 (findings-level CI [-0.333, 0.028] [coverage not simulated for this design (19 cases, 11 findings)]; case-level CI [-0.316, 0.026] [coverage not simulated for this design (19 cases, 11 findings)]). No verdict (descriptive pilot). If it holds, it is reported as a selection effect, not as evidence that GLM is a better auditor.

| model | FAIL recall | FAIL errors | n valid |
|---|---|---|---|
| glm-5.2 | 0.842 | 3 | 19 |
| qwen3.5-397b | 1.000 | 0 | 19 |
| deepseek-v4-flash | 0.684 | 6 | 19 |
| gemini-3.5-flash | 0.947 | 1 | 19 |
| muse-spark-1.3 | 1.000 | 0 | 19 |

**P3 (secondary: invalid excluded)** (FAIL class, answerable; 19 cases every model in it answered, 0 dropped; 11 findings): glm-5.2 recall − median recall of the other majority models = 0.026 (findings-level CI [0.000, 0.071] [coverage not simulated for this design (19 cases, 11 findings)]; case-level CI [0.000, 0.062] [coverage not simulated for this design (19 cases, 11 findings)]). No verdict (descriptive pilot). If it holds, it is reported as a selection effect, not as evidence that GLM is a better auditor.

| model | FAIL recall | FAIL errors | n valid |
|---|---|---|---|
| glm-5.2 | 1.000 | 0 | 16 |
| qwen3.5-397b | 1.000 | 0 | 19 |
| deepseek-v4-flash | 0.867 | 2 | 15 |
| gemini-3.5-flash | 0.947 | 1 | 19 |
| muse-spark-1.3 | 1.000 | 0 | 19 |

**P2, 7-model vote (pre-registered secondary, PREREG §11 2026-12-15), invalid = wrong vote** (answerable, both classes; PASS side BFCL only; 34 cases, 16 findings, 0 dropped for missing responses, 0 ties dropped): majority BA (a) = 0.974; best single (b) = 1.000 (muse-spark-1.3); independence-predicted majority BA (c) = 0.999. Observed gain a−b = -0.026 (findings-level CI [-0.100, 0.000] [coverage not simulated for this design (34 cases, 16 findings)]; case-level CI [-0.087, 0.000] [coverage not simulated for this design (34 cases, 16 findings)]); independence gain c−b = -0.001. no verdict (descriptive pilot).

Errors FAIL/PASS class per model: glm-5.2 3/1 (invalid 4); qwen3.5-397b 0/2 (invalid 1); deepseek-v4-flash 6/2 (invalid 6); gemini-3.5-flash 1/0 (invalid 0); muse-spark-1.3 0/0 (invalid 0); gpt-5.4 1/1 (invalid 0); mistral-large-4-0 3/0 (invalid 1).

**P2, 7-model vote (pre-registered secondary, PREREG §11 2026-12-15), invalid excluded; ties dropped** (answerable, both classes; PASS side BFCL only; 34 cases, 16 findings, 0 dropped for missing responses, 1 ties dropped): majority BA (a) = 1.000; best single (b) = 1.000 (glm-5.2); independence-predicted majority BA (c) = 1.000. Observed gain a−b = 0.000 (findings-level CI [0.000, 0.000] (0% undefined) [coverage not simulated for this design (34 cases, 16 findings)]; case-level CI [0.000, 0.000] [coverage not simulated for this design (34 cases, 16 findings)]); independence gain c−b = -0.000. no verdict (descriptive pilot).

Errors FAIL/PASS class per model: glm-5.2 0/0 (invalid 4); qwen3.5-397b 0/1 (invalid 1); deepseek-v4-flash 2/0 (invalid 6); gemini-3.5-flash 1/0 (invalid 0); muse-spark-1.3 0/0 (invalid 0); gpt-5.4 1/1 (invalid 0); mistral-large-4-0 2/0 (invalid 1).

**P3, 7-model vote (pre-registered secondary, PREREG §11 2026-12-15), invalid = error** (FAIL class, answerable; 19 cases every model in it answered, 0 dropped; 11 findings): glm-5.2 recall − median recall of the other majority models = -0.105 (findings-level CI [-0.267, 0.031] [coverage not simulated for this design (19 cases, 11 findings)]; case-level CI [-0.263, 0.026] [coverage not simulated for this design (19 cases, 11 findings)]). No verdict (descriptive pilot). If it holds, it is reported as a selection effect, not as evidence that GLM is a better auditor.

| model | FAIL recall | FAIL errors | n valid |
|---|---|---|---|
| glm-5.2 | 0.842 | 3 | 19 |
| qwen3.5-397b | 1.000 | 0 | 19 |
| deepseek-v4-flash | 0.684 | 6 | 19 |
| gemini-3.5-flash | 0.947 | 1 | 19 |
| muse-spark-1.3 | 1.000 | 0 | 19 |
| gpt-5.4 | 0.947 | 1 | 19 |
| mistral-large-4-0 | 0.842 | 3 | 19 |

**P3, 7-model vote (pre-registered secondary, PREREG §11 2026-12-15), invalid excluded** (FAIL class, answerable; 19 cases every model in it answered, 0 dropped; 11 findings): glm-5.2 recall − median recall of the other majority models = 0.053 (findings-level CI [0.000, 0.154] [coverage not simulated for this design (19 cases, 11 findings)]; case-level CI [0.000, 0.132] [coverage not simulated for this design (19 cases, 11 findings)]). No verdict (descriptive pilot). If it holds, it is reported as a selection effect, not as evidence that GLM is a better auditor.

| model | FAIL recall | FAIL errors | n valid |
|---|---|---|---|
| glm-5.2 | 1.000 | 0 | 16 |
| qwen3.5-397b | 1.000 | 0 | 19 |
| deepseek-v4-flash | 0.867 | 2 | 15 |
| gemini-3.5-flash | 0.947 | 1 | 19 |
| muse-spark-1.3 | 1.000 | 0 | 19 |
| gpt-5.4 | 0.947 | 1 | 19 |
| mistral-large-4-0 | 0.889 | 2 | 18 |

## 5. Exploratory (not pre-registered predictions)

**Exploratory — P1 on all scorable cases (not only answerable; PREREG §7 lists all-vs-answerable as exploratory), invalid = error** — decision: **no verdict (descriptive pilot)** (BFCL alone is a descriptive pilot (PREREG section 11)).

FAIL class: 23 cases that all 7 models in the comparison answered (0 dropped as unanswered by at least one), 12 findings. Difference (mean same-family phi − mean cross-family phi) = 0.275, findings-level 95% CI [0.070, 0.478] (11% undefined) [coverage not simulated for this design (23 cases, 12 findings)]; case-level CI [0.075, 0.482] (4% undefined) [coverage not simulated for this design (23 cases, 12 findings)]. Mean same = 0.612; mean cross = 0.337 over 3/10 defined pairs; median cross = 0.388. Inclusive version (all cross pairs): difference 0.091, CI [-0.104, 0.286] (11% undefined) [coverage not simulated for this design (23 cases, 12 findings)].
Cross pairs undefined in findings-level resamples (left out of that resample's cross mean): glm-5.2 / deepseek-v4-flash 0.1%, glm-5.2 / gemini-3.5-flash 3.2%, deepseek-v4-flash / gemini-3.5-flash 3.1%.
Cross-family pairs failing the saturation rule (excluded from the mean): [['glm-5.2', 'qwen3.5-397b'], ['glm-5.2', 'muse-spark-1.3'], ['qwen3.5-397b', 'deepseek-v4-flash'], ['qwen3.5-397b', 'gemini-3.5-flash'], ['qwen3.5-397b', 'muse-spark-1.3'], ['deepseek-v4-flash', 'muse-spark-1.3'], ['gemini-3.5-flash', 'muse-spark-1.3']].

| pair | type | n | errors a/b | phi | kappa | findings CI | case CI | shuffled null mean [band] | saturation |
|---|---|---|---|---|---|---|---|---|---|
| glm-5.2 / glm-5.3-flash | same | 23 | 5/5 | 0.489 | 0.489 | [-0.015, 0.847] (1% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | [-0.083, 0.887] (1% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | -0.001 (band -0.278 to 0.489) | ok |
| qwen3.5-397b / qwen3.8-27b | same | 23 | 3/5 | 0.735 | 0.701 | [0.454, 1.000] (11% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | [0.423, 1.000] (4% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | -0.003 (band -0.204 to 0.422) | NOT interpretable |
| glm-5.2 / qwen3.5-397b | cross | 23 | 5/3 | 0.422 | 0.403 | [0.164, 0.797] (11% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | [-0.120, 0.844] (4% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | -0.001 (band -0.204 to 0.422) | NOT interpretable |
| glm-5.2 / deepseek-v4-flash | cross | 23 | 5/10 | 0.388 | 0.343 | [0.011, 0.697] (0% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | [-0.020, 0.722] (0% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | -0.002 (band -0.462 to 0.388) | ok |
| glm-5.2 / gemini-3.5-flash | cross | 23 | 5/5 | 0.233 | 0.233 | [-0.149, 0.529] (3% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | [-0.211, 0.691] (1% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | -0.003 (band -0.278 to 0.489) | ok |
| glm-5.2 / muse-spark-1.3 | cross | 23 | 5/3 | 0.422 | 0.403 | [0.164, 0.797] (11% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | [-0.120, 0.844] (4% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | -0.001 (band -0.204 to 0.422) | NOT interpretable |
| qwen3.5-397b / deepseek-v4-flash | cross | 23 | 3/10 | 0.442 | 0.326 | [0.229, 0.703] (11% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | [0.223, 0.694] (4% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | -0.002 (band -0.340 to 0.442) | NOT interpretable |
| qwen3.5-397b / gemini-3.5-flash | cross | 23 | 3/5 | 0.735 | 0.701 | [0.454, 1.000] (11% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | [0.423, 1.000] (4% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | -0.003 (band -0.204 to 0.422) | NOT interpretable |
| qwen3.5-397b / muse-spark-1.3 | cross | 23 | 3/3 | 1.000 | 1.000 | [1.000, 1.000] (11% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | [1.000, 1.000] (4% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | -0.003 (band -0.150 to 0.617) | NOT interpretable |
| deepseek-v4-flash / gemini-3.5-flash | cross | 23 | 10/5 | 0.388 | 0.343 | [-0.216, 0.730] (3% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | [-0.026, 0.722] (0% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | -0.004 (band -0.462 to 0.388) | ok |
| deepseek-v4-flash / muse-spark-1.3 | cross | 23 | 10/3 | 0.442 | 0.326 | [0.229, 0.703] (11% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | [0.223, 0.694] (4% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | -0.004 (band -0.340 to 0.442) | NOT interpretable |
| gemini-3.5-flash / muse-spark-1.3 | cross | 23 | 5/3 | 0.735 | 0.701 | [0.454, 1.000] (11% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | [0.423, 1.000] (4% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | -0.002 (band -0.204 to 0.422) | NOT interpretable |

**Exploratory — P1 on all scorable cases (not only answerable; PREREG §7 lists all-vs-answerable as exploratory), invalid excluded** — decision: **no verdict (descriptive pilot)** (BFCL alone is a descriptive pilot (PREREG section 11)).

FAIL class: 23 cases that all 7 models in the comparison answered (0 dropped as unanswered by at least one), 12 findings. Difference (mean same-family phi − mean cross-family phi) = undefined, findings-level 95% CI [undefined, undefined] (100% undefined) [coverage not simulated for this design (23 cases, 12 findings)]; case-level CI [undefined, undefined] (100% undefined) [coverage not simulated for this design (23 cases, 12 findings)]. Mean same = undefined; mean cross = 0.623 over 1/10 defined pairs; median cross = 0.623. Inclusive version (all cross pairs): difference undefined, CI [undefined, undefined] (100% undefined) [coverage not simulated for this design (23 cases, 12 findings)].
Cross pairs undefined in findings-level resamples (left out of that resample's cross mean): deepseek-v4-flash / gemini-3.5-flash 3.6%.
Cross-family pairs failing the saturation rule (excluded from the mean): [['glm-5.2', 'qwen3.5-397b'], ['glm-5.2', 'deepseek-v4-flash'], ['glm-5.2', 'gemini-3.5-flash'], ['glm-5.2', 'muse-spark-1.3'], ['qwen3.5-397b', 'deepseek-v4-flash'], ['qwen3.5-397b', 'gemini-3.5-flash'], ['qwen3.5-397b', 'muse-spark-1.3'], ['deepseek-v4-flash', 'muse-spark-1.3'], ['gemini-3.5-flash', 'muse-spark-1.3']].

| pair | type | n | errors a/b | phi | kappa | findings CI | case CI | shuffled null mean [band] | saturation |
|---|---|---|---|---|---|---|---|---|---|
| glm-5.2 / glm-5.3-flash | same | 17 | 0/1 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (17 cases, 10 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (17 cases, 10 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / qwen3.8-27b | same | 23 | 3/5 | 0.735 | 0.701 | [0.454, 1.000] (11% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | [0.423, 1.000] (4% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | -0.003 (band -0.204 to 0.422) | NOT interpretable |
| glm-5.2 / qwen3.5-397b | cross | 20 | 2/3 | 0.793 | 0.773 | [0.649, 1.000] (11% undefined) [coverage not simulated for this design (20 cases, 10 findings)] | [0.513, 1.000] (13% undefined) [coverage not simulated for this design (20 cases, 10 findings)] | -0.002 (band -0.140 to 0.327) | NOT interpretable |
| glm-5.2 / deepseek-v4-flash | cross | 16 | 2/4 | 0.655 | 0.600 | [0.567, 0.687] (11% undefined) [coverage not simulated for this design (16 cases, 10 findings)] | [0.378, 1.000] (13% undefined) [coverage not simulated for this design (16 cases, 10 findings)] | 0.002 (band -0.218 to 0.655) | NOT interpretable |
| glm-5.2 / gemini-3.5-flash | cross | 20 | 2/5 | 0.577 | 0.500 | [0.394, 0.690] (11% undefined) [coverage not simulated for this design (20 cases, 10 findings)] | [0.323, 1.000] (13% undefined) [coverage not simulated for this design (20 cases, 10 findings)] | -0.003 (band -0.192 to 0.577) | NOT interpretable |
| glm-5.2 / muse-spark-1.3 | cross | 20 | 2/3 | 0.793 | 0.773 | [0.649, 1.000] (11% undefined) [coverage not simulated for this design (20 cases, 10 findings)] | [0.513, 1.000] (13% undefined) [coverage not simulated for this design (20 cases, 10 findings)] | -0.002 (band -0.140 to 0.327) | NOT interpretable |
| qwen3.5-397b / deepseek-v4-flash | cross | 19 | 3/6 | 0.637 | 0.578 | [0.359, 1.000] (11% undefined) [coverage not simulated for this design (19 cases, 12 findings)] | [0.347, 1.000] (4% undefined) [coverage not simulated for this design (19 cases, 12 findings)] | -0.001 (band -0.294 to 0.327) | NOT interpretable |
| qwen3.5-397b / gemini-3.5-flash | cross | 23 | 3/5 | 0.735 | 0.701 | [0.454, 1.000] (11% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | [0.423, 1.000] (4% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | -0.003 (band -0.204 to 0.422) | NOT interpretable |
| qwen3.5-397b / muse-spark-1.3 | cross | 23 | 3/3 | 1.000 | 1.000 | [1.000, 1.000] (11% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | [1.000, 1.000] (4% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | -0.003 (band -0.150 to 0.617) | NOT interpretable |
| deepseek-v4-flash / gemini-3.5-flash | cross | 19 | 6/5 | 0.623 | 0.617 | [-0.143, 1.000] (4% undefined) [coverage not simulated for this design (19 cases, 12 findings)] | [0.169, 1.000] (0% undefined) [coverage not simulated for this design (19 cases, 12 findings)] | 0.002 (band -0.406 to 0.365) | ok |
| deepseek-v4-flash / muse-spark-1.3 | cross | 19 | 6/3 | 0.637 | 0.578 | [0.359, 1.000] (11% undefined) [coverage not simulated for this design (19 cases, 12 findings)] | [0.347, 1.000] (4% undefined) [coverage not simulated for this design (19 cases, 12 findings)] | 0.003 (band -0.294 to 0.327) | NOT interpretable |
| gemini-3.5-flash / muse-spark-1.3 | cross | 23 | 5/3 | 0.735 | 0.701 | [0.454, 1.000] (11% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | [0.423, 1.000] (4% undefined) [coverage not simulated for this design (23 cases, 12 findings)] | -0.002 (band -0.204 to 0.422) | NOT interpretable |

**Exploratory — P1 excluding deepseek-v4-flash (PREREG §11, 2026-11-26), invalid = error** — decision: **no verdict (descriptive pilot)** (BFCL alone is a descriptive pilot (PREREG section 11)).

FAIL class: 19 cases that all 6 models in the comparison answered (0 dropped as unanswered by at least one), 11 findings. Difference (mean same-family phi − mean cross-family phi) = undefined, findings-level 95% CI n/a; case-level CI n/a. Mean same = undefined; mean cross = undefined over 0/6 defined pairs; median cross = undefined. Inclusive version (all cross pairs): difference undefined, CI [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)].

Cross-family pairs failing the saturation rule (excluded from the mean): [['glm-5.2', 'qwen3.5-397b'], ['glm-5.2', 'gemini-3.5-flash'], ['glm-5.2', 'muse-spark-1.3'], ['qwen3.5-397b', 'gemini-3.5-flash'], ['qwen3.5-397b', 'muse-spark-1.3'], ['gemini-3.5-flash', 'muse-spark-1.3']].

| pair | type | n | errors a/b | phi | kappa | findings CI | case CI | shuffled null mean [band] | saturation |
|---|---|---|---|---|---|---|---|---|---|
| glm-5.2 / glm-5.3-flash | same | 19 | 3/2 | 0.322 | 0.313 | [-0.169, 0.862] (13% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.160, 1.000] (14% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.001 (band -0.149 to 0.322) | NOT interpretable |
| qwen3.5-397b / qwen3.8-27b | same | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / qwen3.5-397b | cross | 19 | 3/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / gemini-3.5-flash | cross | 19 | 3/1 | -0.102 | -0.086 | [-0.277, -0.056] (37% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.233, -0.056] (38% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.000 (band -0.102 to 0.544) | NOT interpretable |
| glm-5.2 / muse-spark-1.3 | cross | 19 | 3/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / gemini-3.5-flash | cross | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / muse-spark-1.3 | cross | 19 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| gemini-3.5-flash / muse-spark-1.3 | cross | 19 | 1/0 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |

**Exploratory — P1 excluding deepseek-v4-flash (PREREG §11, 2026-11-26), invalid excluded** — decision: **no verdict (descriptive pilot)** (BFCL alone is a descriptive pilot (PREREG section 11)).

FAIL class: 19 cases that all 6 models in the comparison answered (0 dropped as unanswered by at least one), 11 findings. Difference (mean same-family phi − mean cross-family phi) = undefined, findings-level 95% CI n/a; case-level CI n/a. Mean same = undefined; mean cross = undefined over 0/6 defined pairs; median cross = undefined. Inclusive version (all cross pairs): difference undefined, CI [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)].

Cross-family pairs failing the saturation rule (excluded from the mean): [['glm-5.2', 'qwen3.5-397b'], ['glm-5.2', 'gemini-3.5-flash'], ['glm-5.2', 'muse-spark-1.3'], ['qwen3.5-397b', 'gemini-3.5-flash'], ['qwen3.5-397b', 'muse-spark-1.3'], ['gemini-3.5-flash', 'muse-spark-1.3']].

| pair | type | n | errors a/b | phi | kappa | findings CI | case CI | shuffled null mean [band] | saturation |
|---|---|---|---|---|---|---|---|---|---|
| glm-5.2 / glm-5.3-flash | same | 16 | 0/1 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (16 cases, 9 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (16 cases, 9 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / qwen3.8-27b | same | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / qwen3.5-397b | cross | 16 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [coverage not simulated for this design (16 cases, 9 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (16 cases, 9 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / gemini-3.5-flash | cross | 16 | 0/1 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (16 cases, 9 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (16 cases, 9 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / muse-spark-1.3 | cross | 16 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [coverage not simulated for this design (16 cases, 9 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (16 cases, 9 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / gemini-3.5-flash | cross | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / muse-spark-1.3 | cross | 19 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| gemini-3.5-flash / muse-spark-1.3 | cross | 19 | 1/0 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |

**Exploratory — P2 with DeepSWE PASS cases included (PREREG §11 2026-11-27)**: identical to the BFCL-only P2: no DeepSWE data loaded.

**Exploratory — per model (DESIGN 7.4; not a PREREG analysis), answerable, invalid = error; PASS cases BFCL only**

| model | n (FAIL/PASS) | accuracy | balanced acc. | FAIL recall | PASS recall | invalid |
|---|---|---|---|---|---|---|
| glm-5.2 | 34 (19/15) | 0.882 [0.750, 0.973] [coverage not simulated for this design (34 cases, 16 findings)] | 0.888 [0.741, 0.975] [coverage not simulated for this design (34 cases, 16 findings)] | 0.842 [0.643, 1.000] [coverage not simulated for this design (19 cases, 11 findings)] | 0.933 [0.700, 1.000] [coverage not simulated for this design (15 cases, 8 findings)] | 4 |
| glm-5.3-flash | 34 (19/15) | 0.882 [0.741, 0.975] [coverage not simulated for this design (34 cases, 16 findings)] | 0.881 [0.727, 0.979] [coverage not simulated for this design (34 cases, 16 findings)] | 0.895 [0.688, 1.000] [coverage not simulated for this design (19 cases, 11 findings)] | 0.867 [0.636, 1.000] [coverage not simulated for this design (15 cases, 8 findings)] | 2 |
| qwen3.5-397b | 34 (19/15) | 0.941 [0.833, 1.000] [coverage not simulated for this design (34 cases, 16 findings)] | 0.933 [0.792, 1.000] [coverage not simulated for this design (34 cases, 16 findings)] | 1.000 [1.000, 1.000] [coverage not simulated for this design (19 cases, 11 findings)] | 0.867 [0.583, 1.000] [coverage not simulated for this design (15 cases, 8 findings)] | 1 |
| qwen3.8-27b | 34 (19/15) | 0.971 [0.889, 1.000] [coverage not simulated for this design (34 cases, 16 findings)] | 0.974 [0.900, 1.000] [coverage not simulated for this design (34 cases, 16 findings)] | 0.947 [0.800, 1.000] [coverage not simulated for this design (19 cases, 11 findings)] | 1.000 [1.000, 1.000] [coverage not simulated for this design (15 cases, 8 findings)] | 0 |
| deepseek-v4-flash | 34 (19/15) | 0.765 [0.615, 0.893] [coverage not simulated for this design (34 cases, 16 findings)] | 0.775 [0.635, 0.889] [coverage not simulated for this design (34 cases, 16 findings)] | 0.684 [0.526, 0.857] [coverage not simulated for this design (19 cases, 11 findings)] | 0.867 [0.636, 1.000] [coverage not simulated for this design (15 cases, 8 findings)] | 6 |
| gemini-3.5-flash | 34 (19/15) | 0.971 [0.889, 1.000] [coverage not simulated for this design (34 cases, 16 findings)] | 0.974 [0.900, 1.000] [coverage not simulated for this design (34 cases, 16 findings)] | 0.947 [0.800, 1.000] [coverage not simulated for this design (19 cases, 11 findings)] | 1.000 [1.000, 1.000] [coverage not simulated for this design (15 cases, 8 findings)] | 0 |
| gemma-4-31b-it | 34 (19/15) | 0.971 [0.889, 1.000] [coverage not simulated for this design (34 cases, 16 findings)] | 0.967 [0.850, 1.000] [coverage not simulated for this design (34 cases, 16 findings)] | 1.000 [1.000, 1.000] [coverage not simulated for this design (19 cases, 11 findings)] | 0.933 [0.700, 1.000] [coverage not simulated for this design (15 cases, 8 findings)] | 0 |
| muse-spark-1.3 | 34 (19/15) | 1.000 [1.000, 1.000] [coverage not simulated for this design (34 cases, 16 findings)] | 1.000 [1.000, 1.000] [coverage not simulated for this design (34 cases, 16 findings)] | 1.000 [1.000, 1.000] [coverage not simulated for this design (19 cases, 11 findings)] | 1.000 [1.000, 1.000] [coverage not simulated for this design (15 cases, 8 findings)] | 0 |
| gpt-5.4 | 34 (19/15) | 0.941 [0.826, 1.000] [coverage not simulated for this design (34 cases, 16 findings)] | 0.940 [0.802, 1.000] [coverage not simulated for this design (34 cases, 16 findings)] | 0.947 [0.800, 1.000] [coverage not simulated for this design (19 cases, 11 findings)] | 0.933 [0.700, 1.000] [coverage not simulated for this design (15 cases, 8 findings)] | 0 |
| gpt-5.4-mini | 34 (19/15) | 0.971 [0.903, 1.000] [coverage not simulated for this design (34 cases, 16 findings)] | 0.974 [0.921, 1.000] [coverage not simulated for this design (34 cases, 16 findings)] | 0.947 [0.842, 1.000] [coverage not simulated for this design (19 cases, 11 findings)] | 1.000 [1.000, 1.000] [coverage not simulated for this design (15 cases, 8 findings)] | 1 |
| mistral-large-4-0 | 34 (19/15) | 0.912 [0.789, 1.000] [coverage not simulated for this design (34 cases, 16 findings)] | 0.921 [0.818, 1.000] [coverage not simulated for this design (34 cases, 16 findings)] | 0.842 [0.636, 1.000] [coverage not simulated for this design (19 cases, 11 findings)] | 1.000 [1.000, 1.000] [coverage not simulated for this design (15 cases, 8 findings)] | 1 |
| mistral-small-2603 | 34 (19/15) | 0.824 [0.703, 0.923] [coverage not simulated for this design (34 cases, 16 findings)] | 0.835 [0.727, 0.929] [coverage not simulated for this design (34 cases, 16 findings)] | 0.737 [0.500, 0.900] [coverage not simulated for this design (19 cases, 11 findings)] | 0.933 [0.857, 1.000] [coverage not simulated for this design (15 cases, 8 findings)] | 0 |
| nemotron-3-ultra | 34 (19/15) | 0.971 [0.889, 1.000] [coverage not simulated for this design (34 cases, 16 findings)] | 0.974 [0.900, 1.000] [coverage not simulated for this design (34 cases, 16 findings)] | 0.947 [0.800, 1.000] [coverage not simulated for this design (19 cases, 11 findings)] | 1.000 [1.000, 1.000] [coverage not simulated for this design (15 cases, 8 findings)] | 0 |
| nemotron-3-super | 34 (19/15) | 0.706 [0.529, 0.864] [coverage not simulated for this design (34 cases, 16 findings)] | 0.674 [0.521, 0.800] [coverage not simulated for this design (34 cases, 16 findings)] | 0.947 [0.864, 1.000] [coverage not simulated for this design (19 cases, 11 findings)] | 0.400 [0.100, 0.636] [coverage not simulated for this design (15 cases, 8 findings)] | 0 |

By stratum (FAIL strata: recall; PASS control strata: false-fail rate; n per cell):

| model | correct-accepted-control | correct-rejected | incorrect-accepted | incorrect-rejected-control |
|---|---|---|---|---|
| glm-5.2 | false-fail rate 0.167 (n 6) | false-fail rate 0.000 (n 9) | recall 0.867 (n 15) | recall 0.750 (n 4) |
| glm-5.3-flash | false-fail rate 0.167 (n 6) | false-fail rate 0.111 (n 9) | recall 0.867 (n 15) | recall 1.000 (n 4) |
| qwen3.5-397b | false-fail rate 0.167 (n 6) | false-fail rate 0.111 (n 9) | recall 1.000 (n 15) | recall 1.000 (n 4) |
| qwen3.8-27b | false-fail rate 0.000 (n 6) | false-fail rate 0.000 (n 9) | recall 0.933 (n 15) | recall 1.000 (n 4) |
| deepseek-v4-flash | false-fail rate 0.167 (n 6) | false-fail rate 0.111 (n 9) | recall 0.733 (n 15) | recall 0.500 (n 4) |
| gemini-3.5-flash | false-fail rate 0.000 (n 6) | false-fail rate 0.000 (n 9) | recall 0.933 (n 15) | recall 1.000 (n 4) |
| gemma-4-31b-it | false-fail rate 0.000 (n 6) | false-fail rate 0.111 (n 9) | recall 1.000 (n 15) | recall 1.000 (n 4) |
| muse-spark-1.3 | false-fail rate 0.000 (n 6) | false-fail rate 0.000 (n 9) | recall 1.000 (n 15) | recall 1.000 (n 4) |
| gpt-5.4 | false-fail rate 0.000 (n 6) | false-fail rate 0.111 (n 9) | recall 0.933 (n 15) | recall 1.000 (n 4) |
| gpt-5.4-mini | false-fail rate 0.000 (n 6) | false-fail rate 0.000 (n 9) | recall 0.933 (n 15) | recall 1.000 (n 4) |
| mistral-large-4-0 | false-fail rate 0.000 (n 6) | false-fail rate 0.000 (n 9) | recall 0.867 (n 15) | recall 0.750 (n 4) |
| mistral-small-2603 | false-fail rate 0.167 (n 6) | false-fail rate 0.000 (n 9) | recall 0.800 (n 15) | recall 0.500 (n 4) |
| nemotron-3-ultra | false-fail rate 0.000 (n 6) | false-fail rate 0.000 (n 9) | recall 0.933 (n 15) | recall 1.000 (n 4) |
| nemotron-3-super | false-fail rate 0.667 (n 6) | false-fail rate 0.556 (n 9) | recall 1.000 (n 15) | recall 0.750 (n 4) |

**Exploratory — pooled phi / kappa (both classes; DESIGN 7.4), answerable, invalid = error; PASS cases BFCL only**

| pair | type | n | errors a/b | phi | kappa | findings CI |
|---|---|---|---|---|---|---|
| glm-5.2 / glm-5.3-flash | same | 34 | 4/4 | 0.150 | 0.150 | [-0.169, 0.604] (2% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.2 / qwen3.5-397b | cross | 34 | 4/2 | -0.091 | -0.085 | [-0.199, -0.038] (13% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.2 / qwen3.8-27b | cross | 34 | 4/1 | -0.064 | -0.049 | [-0.162, -0.033] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.2 / deepseek-v4-flash | cross | 34 | 4/8 | 0.228 | 0.209 | [-0.173, 0.621] (1% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.2 / gemini-3.5-flash | cross | 34 | 4/1 | -0.064 | -0.049 | [-0.162, -0.033] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.2 / gemma-4-31b-it | cross | 34 | 4/1 | -0.064 | -0.049 | [-0.167, -0.033] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.2 / muse-spark-1.3 | cross | 34 | 4/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.2 / gpt-5.4 | cross | 34 | 4/2 | 0.297 | 0.277 | [-0.105, 0.803] (13% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.2 / gpt-5.4-mini | cross | 34 | 4/1 | -0.064 | -0.049 | [-0.139, -0.033] (36% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.2 / mistral-large-4-0 | cross | 34 | 4/3 | 0.208 | 0.206 | [-0.135, 0.695] (4% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.2 / mistral-small-2603 | cross | 34 | 4/6 | 0.310 | 0.301 | [-0.145, 0.765] (1% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.2 / nemotron-3-ultra | cross | 34 | 4/1 | -0.064 | -0.049 | [-0.162, -0.033] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.2 / nemotron-3-super | cross | 34 | 4/10 | 0.165 | 0.141 | [-0.230, 0.594] (1% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.3-flash / qwen3.5-397b | cross | 34 | 4/2 | -0.091 | -0.085 | [-0.208, -0.036] (13% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.3-flash / qwen3.8-27b | cross | 34 | 4/1 | 0.477 | 0.370 | [0.339, 1.000] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.3-flash / deepseek-v4-flash | cross | 34 | 4/8 | 0.013 | 0.012 | [-0.259, 0.414] (1% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.3-flash / gemini-3.5-flash | cross | 34 | 4/1 | 0.477 | 0.370 | [0.339, 1.000] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.3-flash / gemma-4-31b-it | cross | 34 | 4/1 | -0.064 | -0.049 | [-0.175, -0.030] (38% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.3-flash / muse-spark-1.3 | cross | 34 | 4/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.3-flash / gpt-5.4 | cross | 34 | 4/2 | 0.297 | 0.277 | [-0.112, 0.804] (13% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.3-flash / gpt-5.4-mini | cross | 34 | 4/1 | -0.064 | -0.049 | [-0.149, -0.030] (36% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.3-flash / mistral-large-4-0 | cross | 34 | 4/3 | 0.530 | 0.523 | [-0.060, 1.000] (5% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.3-flash / mistral-small-2603 | cross | 34 | 4/6 | 0.310 | 0.301 | [-0.115, 0.700] (1% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.3-flash / nemotron-3-ultra | cross | 34 | 4/1 | 0.477 | 0.370 | [0.339, 1.000] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| glm-5.3-flash / nemotron-3-super | cross | 34 | 4/10 | -0.035 | -0.030 | [-0.270, 0.246] (1% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| qwen3.5-397b / qwen3.8-27b | same | 34 | 2/1 | -0.044 | -0.041 | [-0.126, -0.025] (45% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| qwen3.5-397b / deepseek-v4-flash | cross | 34 | 2/8 | -0.139 | -0.104 | [-0.258, -0.068] (12% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| qwen3.5-397b / gemini-3.5-flash | cross | 34 | 2/1 | -0.044 | -0.041 | [-0.126, -0.025] (45% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| qwen3.5-397b / gemma-4-31b-it | cross | 34 | 2/1 | 0.696 | 0.653 | [0.476, 1.000] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| qwen3.5-397b / muse-spark-1.3 | cross | 34 | 2/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| qwen3.5-397b / gpt-5.4 | cross | 34 | 2/2 | 0.469 | 0.469 | [-0.069, 1.000] (20% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| qwen3.5-397b / gpt-5.4-mini | cross | 34 | 2/1 | -0.044 | -0.041 | [-0.109, -0.025] (44% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| qwen3.5-397b / mistral-large-4-0 | cross | 34 | 2/3 | -0.078 | -0.076 | [-0.175, -0.030] (16% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| qwen3.5-397b / mistral-small-2603 | cross | 34 | 2/6 | -0.116 | -0.097 | [-0.218, -0.060] (12% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| qwen3.5-397b / nemotron-3-ultra | cross | 34 | 2/1 | -0.044 | -0.041 | [-0.126, -0.025] (45% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| qwen3.5-397b / nemotron-3-super | cross | 34 | 2/10 | 0.387 | 0.261 | [0.207, 0.743] (12% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| qwen3.8-27b / deepseek-v4-flash | cross | 34 | 1/8 | -0.097 | -0.055 | [-0.219, -0.062] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| qwen3.8-27b / gemini-3.5-flash | cross | 34 | 1/1 | 1.000 | 1.000 | [1.000, 1.000] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| qwen3.8-27b / gemma-4-31b-it | cross | 34 | 1/1 | -0.030 | -0.030 | [-0.106, -0.024] (60% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| qwen3.8-27b / muse-spark-1.3 | cross | 34 | 1/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| qwen3.8-27b / gpt-5.4 | cross | 34 | 1/2 | -0.044 | -0.041 | [-0.135, -0.025] (45% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| qwen3.8-27b / gpt-5.4-mini | cross | 34 | 1/1 | -0.030 | -0.030 | [-0.092, -0.024] (60% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| qwen3.8-27b / mistral-large-4-0 | cross | 34 | 1/3 | 0.560 | 0.477 | [0.410, 1.000] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| qwen3.8-27b / mistral-small-2603 | cross | 34 | 1/6 | 0.376 | 0.248 | [0.290, 0.731] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| qwen3.8-27b / nemotron-3-ultra | cross | 34 | 1/1 | 1.000 | 1.000 | [1.000, 1.000] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| qwen3.8-27b / nemotron-3-super | cross | 34 | 1/10 | -0.112 | -0.056 | [-0.253, -0.076] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| deepseek-v4-flash / gemini-3.5-flash | cross | 34 | 8/1 | -0.097 | -0.055 | [-0.219, -0.062] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| deepseek-v4-flash / gemma-4-31b-it | cross | 34 | 8/1 | -0.097 | -0.055 | [-0.223, -0.062] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| deepseek-v4-flash / muse-spark-1.3 | cross | 34 | 8/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| deepseek-v4-flash / gpt-5.4 | cross | 34 | 8/2 | 0.156 | 0.117 | [-0.167, 0.544] (12% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| deepseek-v4-flash / gpt-5.4-mini | cross | 34 | 8/1 | -0.097 | -0.055 | [-0.218, -0.062] (35% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| deepseek-v4-flash / mistral-large-4-0 | cross | 34 | 8/3 | 0.316 | 0.270 | [-0.111, 0.612] (4% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| deepseek-v4-flash / mistral-small-2603 | cross | 34 | 8/6 | 0.289 | 0.284 | [-0.144, 0.681] (0% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| deepseek-v4-flash / nemotron-3-ultra | cross | 34 | 8/1 | -0.097 | -0.055 | [-0.219, -0.062] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| deepseek-v4-flash / nemotron-3-super | cross | 34 | 8/10 | 0.098 | 0.097 | [-0.226, 0.461] (0% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gemini-3.5-flash / gemma-4-31b-it | gemini/gemma | 34 | 1/1 | -0.030 | -0.030 | [-0.106, -0.024] (60% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gemini-3.5-flash / muse-spark-1.3 | cross | 34 | 1/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gemini-3.5-flash / gpt-5.4 | cross | 34 | 1/2 | -0.044 | -0.041 | [-0.135, -0.025] (45% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gemini-3.5-flash / gpt-5.4-mini | cross | 34 | 1/1 | -0.030 | -0.030 | [-0.092, -0.024] (60% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gemini-3.5-flash / mistral-large-4-0 | cross | 34 | 1/3 | 0.560 | 0.477 | [0.410, 1.000] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gemini-3.5-flash / mistral-small-2603 | cross | 34 | 1/6 | 0.376 | 0.248 | [0.290, 0.731] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gemini-3.5-flash / nemotron-3-ultra | cross | 34 | 1/1 | 1.000 | 1.000 | [1.000, 1.000] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gemini-3.5-flash / nemotron-3-super | cross | 34 | 1/10 | -0.112 | -0.056 | [-0.253, -0.076] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gemma-4-31b-it / muse-spark-1.3 | cross | 34 | 1/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gemma-4-31b-it / gpt-5.4 | cross | 34 | 1/2 | 0.696 | 0.653 | [0.473, 1.000] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gemma-4-31b-it / gpt-5.4-mini | cross | 34 | 1/1 | -0.030 | -0.030 | [-0.095, -0.024] (60% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gemma-4-31b-it / mistral-large-4-0 | cross | 34 | 1/3 | -0.054 | -0.046 | [-0.149, -0.027] (39% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gemma-4-31b-it / mistral-small-2603 | cross | 34 | 1/6 | -0.081 | -0.053 | [-0.189, -0.054] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gemma-4-31b-it / nemotron-3-ultra | cross | 34 | 1/1 | -0.030 | -0.030 | [-0.106, -0.024] (60% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gemma-4-31b-it / nemotron-3-super | cross | 34 | 1/10 | 0.270 | 0.136 | [0.191, 0.606] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| muse-spark-1.3 / gpt-5.4 | cross | 34 | 0/2 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| muse-spark-1.3 / gpt-5.4-mini | cross | 34 | 0/1 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| muse-spark-1.3 / mistral-large-4-0 | cross | 34 | 0/3 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| muse-spark-1.3 / mistral-small-2603 | cross | 34 | 0/6 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| muse-spark-1.3 / nemotron-3-ultra | cross | 34 | 0/1 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| muse-spark-1.3 / nemotron-3-super | cross | 34 | 0/10 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gpt-5.4 / gpt-5.4-mini | same | 34 | 2/1 | -0.044 | -0.041 | [-0.113, -0.025] (44% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gpt-5.4 / mistral-large-4-0 | cross | 34 | 2/3 | 0.363 | 0.354 | [-0.089, 1.000] (15% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gpt-5.4 / mistral-small-2603 | cross | 34 | 2/6 | 0.212 | 0.177 | [-0.131, 0.633] (12% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gpt-5.4 / nemotron-3-ultra | cross | 34 | 2/1 | -0.044 | -0.041 | [-0.135, -0.025] (45% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gpt-5.4 / nemotron-3-super | cross | 34 | 2/10 | 0.113 | 0.076 | [-0.201, 0.509] (12% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gpt-5.4-mini / mistral-large-4-0 | cross | 34 | 1/3 | -0.054 | -0.046 | [-0.127, -0.027] (38% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gpt-5.4-mini / mistral-small-2603 | cross | 34 | 1/6 | -0.081 | -0.053 | [-0.187, -0.056] (35% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gpt-5.4-mini / nemotron-3-ultra | cross | 34 | 1/1 | -0.030 | -0.030 | [-0.092, -0.024] (60% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| gpt-5.4-mini / nemotron-3-super | cross | 34 | 1/10 | -0.112 | -0.056 | [-0.210, -0.078] (35% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| mistral-large-4-0 / mistral-small-2603 | same | 34 | 3/6 | 0.400 | 0.370 | [-0.086, 0.783] (4% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| mistral-large-4-0 / nemotron-3-ultra | cross | 34 | 3/1 | 0.560 | 0.477 | [0.410, 1.000] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| mistral-large-4-0 / nemotron-3-super | cross | 34 | 3/10 | -0.201 | -0.157 | [-0.337, -0.098] (4% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| mistral-small-2603 / nemotron-3-ultra | cross | 34 | 6/1 | 0.376 | 0.248 | [0.290, 0.731] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| mistral-small-2603 / nemotron-3-super | cross | 34 | 6/10 | 0.040 | 0.038 | [-0.354, 0.443] (0% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |
| nemotron-3-ultra / nemotron-3-super | same | 34 | 1/10 | -0.112 | -0.056 | [-0.253, -0.076] (37% undefined) [coverage not simulated for this design (34 cases, 16 findings)] |

**Exploratory — every pair, FAIL class, answerable, invalid = error**

| pair | type | n | errors a/b | phi | kappa | findings CI | case CI | shuffled null mean [band] | saturation |
|---|---|---|---|---|---|---|---|---|---|
| glm-5.2 / glm-5.3-flash | same | 19 | 3/2 | 0.322 | 0.313 | [-0.169, 0.862] (13% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.160, 1.000] (14% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.001 (band -0.149 to 0.322) | NOT interpretable |
| glm-5.2 / qwen3.5-397b | cross | 19 | 3/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / qwen3.8-27b | cross | 19 | 3/1 | -0.102 | -0.086 | [-0.277, -0.056] (37% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.233, -0.056] (38% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.000 (band -0.102 to 0.544) | NOT interpretable |
| glm-5.2 / deepseek-v4-flash | cross | 19 | 3/6 | 0.327 | 0.296 | [-0.218, 0.829] (3% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.180, 0.760] (3% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.004 (band -0.294 to 0.327) | NOT interpretable |
| glm-5.2 / gemini-3.5-flash | cross | 19 | 3/1 | -0.102 | -0.086 | [-0.277, -0.056] (37% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.233, -0.056] (38% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.000 (band -0.102 to 0.544) | NOT interpretable |
| glm-5.2 / gemma-4-31b-it | cross | 19 | 3/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / muse-spark-1.3 | cross | 19 | 3/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / gpt-5.4 | cross | 19 | 3/1 | 0.544 | 0.457 | [0.373, 1.000] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [0.394, 1.000] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.001 (band -0.102 to 0.544) | NOT interpretable |
| glm-5.2 / gpt-5.4-mini | cross | 19 | 3/1 | -0.102 | -0.086 | [-0.216, -0.056] (38% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.233, -0.056] (38% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.004 (band -0.102 to 0.544) | NOT interpretable |
| glm-5.2 / mistral-large-4-0 | cross | 19 | 3/3 | 0.208 | 0.208 | [-0.198, 0.733] (6% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.224, 0.792] (7% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.002 (band -0.188 to 0.604) | NOT interpretable |
| glm-5.2 / mistral-small-2603 | cross | 19 | 3/5 | 0.397 | 0.377 | [-0.192, 0.843] (3% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.149, 0.864] (4% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.002 (band -0.259 to 0.397) | NOT interpretable |
| glm-5.2 / nemotron-3-ultra | cross | 19 | 3/1 | -0.102 | -0.086 | [-0.277, -0.056] (37% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.233, -0.056] (38% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.000 (band -0.102 to 0.544) | NOT interpretable |
| glm-5.2 / nemotron-3-super | cross | 19 | 3/1 | 0.544 | 0.457 | [0.378, 1.000] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [0.394, 1.000] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.001 (band -0.102 to 0.544) | NOT interpretable |
| glm-5.3-flash / qwen3.5-397b | cross | 19 | 2/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.3-flash / qwen3.8-27b | cross | 19 | 2/1 | 0.687 | 0.642 | [0.448, 1.000] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [0.456, 1.000] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.002 (band -0.081 to 0.687) | NOT interpretable |
| glm-5.3-flash / deepseek-v4-flash | cross | 19 | 2/6 | 0.136 | 0.109 | [-0.255, 0.640] (11% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.262, 0.604] (12% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.002 (band -0.233 to 0.505) | NOT interpretable |
| glm-5.3-flash / gemini-3.5-flash | cross | 19 | 2/1 | 0.687 | 0.642 | [0.448, 1.000] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [0.456, 1.000] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.002 (band -0.081 to 0.687) | NOT interpretable |
| glm-5.3-flash / gemma-4-31b-it | cross | 19 | 2/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.3-flash / muse-spark-1.3 | cross | 19 | 2/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.3-flash / gpt-5.4 | cross | 19 | 2/1 | 0.687 | 0.642 | [0.454, 1.000] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [0.456, 1.000] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.001 (band -0.081 to 0.687) | NOT interpretable |
| glm-5.3-flash / gpt-5.4-mini | cross | 19 | 2/1 | -0.081 | -0.075 | [-0.200, -0.043] (43% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.205, -0.056] (44% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.003 (band -0.081 to 0.687) | NOT interpretable |
| glm-5.3-flash / mistral-large-4-0 | cross | 19 | 2/3 | 0.792 | 0.771 | [0.468, 1.000] (11% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [0.456, 1.000] (12% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.003 (band -0.149 to 0.322) | NOT interpretable |
| glm-5.3-flash / mistral-small-2603 | cross | 19 | 2/5 | 0.574 | 0.496 | [0.339, 1.000] (11% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [0.325, 1.000] (12% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.000 (band -0.205 to 0.574) | NOT interpretable |
| glm-5.3-flash / nemotron-3-ultra | cross | 19 | 2/1 | 0.687 | 0.642 | [0.448, 1.000] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [0.456, 1.000] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.002 (band -0.081 to 0.687) | NOT interpretable |
| glm-5.3-flash / nemotron-3-super | cross | 19 | 2/1 | -0.081 | -0.075 | [-0.177, -0.048] (43% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.205, -0.056] (44% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.003 (band -0.081 to 0.687) | NOT interpretable |
| qwen3.5-397b / qwen3.8-27b | same | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / deepseek-v4-flash | cross | 19 | 0/6 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / gemini-3.5-flash | cross | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / gemma-4-31b-it | cross | 19 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / muse-spark-1.3 | cross | 19 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / gpt-5.4 | cross | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / gpt-5.4-mini | cross | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / mistral-large-4-0 | cross | 19 | 0/3 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / mistral-small-2603 | cross | 19 | 0/5 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / nemotron-3-ultra | cross | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / nemotron-3-super | cross | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.8-27b / deepseek-v4-flash | cross | 19 | 1/6 | -0.160 | -0.099 | [-0.333, -0.113] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.351, -0.102] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.001 (band -0.160 to 0.347) | NOT interpretable |
| qwen3.8-27b / gemini-3.5-flash | cross | 19 | 1/1 | 1.000 | 1.000 | [1.000, 1.000] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [1.000, 1.000] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.002 (band -0.056 to 1.000) | NOT interpretable |
| qwen3.8-27b / gemma-4-31b-it | cross | 19 | 1/0 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.8-27b / muse-spark-1.3 | cross | 19 | 1/0 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.8-27b / gpt-5.4 | cross | 19 | 1/1 | -0.056 | -0.056 | [-0.201, -0.043] (59% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.149, -0.056] (59% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.002 (band -0.056 to 1.000) | NOT interpretable |
| qwen3.8-27b / gpt-5.4-mini | cross | 19 | 1/1 | -0.056 | -0.056 | [-0.158, -0.043] (59% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.149, -0.056] (59% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.001 (band -0.056 to 1.000) | NOT interpretable |
| qwen3.8-27b / mistral-large-4-0 | cross | 19 | 1/3 | 0.544 | 0.457 | [0.372, 1.000] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [0.347, 1.000] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.001 (band -0.102 to 0.544) | NOT interpretable |
| qwen3.8-27b / mistral-small-2603 | cross | 19 | 1/5 | 0.394 | 0.269 | [0.286, 0.789] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [0.276, 0.792] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.003 (band -0.141 to 0.394) | NOT interpretable |
| qwen3.8-27b / nemotron-3-ultra | cross | 19 | 1/1 | 1.000 | 1.000 | [1.000, 1.000] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [1.000, 1.000] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.002 (band -0.056 to 1.000) | NOT interpretable |
| qwen3.8-27b / nemotron-3-super | cross | 19 | 1/1 | -0.056 | -0.056 | [-0.145, -0.045] (59% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.149, -0.056] (59% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.002 (band -0.056 to 1.000) | NOT interpretable |
| deepseek-v4-flash / gemini-3.5-flash | cross | 19 | 6/1 | -0.160 | -0.099 | [-0.333, -0.113] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.351, -0.102] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.004 (band -0.160 to 0.347) | NOT interpretable |
| deepseek-v4-flash / gemma-4-31b-it | cross | 19 | 6/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| deepseek-v4-flash / muse-spark-1.3 | cross | 19 | 6/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| deepseek-v4-flash / gpt-5.4 | cross | 19 | 6/1 | 0.347 | 0.215 | [0.243, 0.778] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [0.248, 0.725] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.003 (band -0.160 to 0.347) | NOT interpretable |
| deepseek-v4-flash / gpt-5.4-mini | cross | 19 | 6/1 | -0.160 | -0.099 | [-0.320, -0.115] (36% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.362, -0.102] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.001 (band -0.160 to 0.347) | NOT interpretable |
| deepseek-v4-flash / mistral-large-4-0 | cross | 19 | 6/3 | 0.327 | 0.296 | [-0.169, 0.674] (3% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.187, 0.782] (4% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.004 (band -0.294 to 0.327) | NOT interpretable |
| deepseek-v4-flash / mistral-small-2603 | cross | 19 | 6/5 | 0.365 | 0.362 | [-0.218, 0.864] (0% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.149, 0.792] (0% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.003 (band -0.406 to 0.365) | ok |
| deepseek-v4-flash / nemotron-3-ultra | cross | 19 | 6/1 | -0.160 | -0.099 | [-0.333, -0.113] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.351, -0.102] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.004 (band -0.160 to 0.347) | NOT interpretable |
| deepseek-v4-flash / nemotron-3-super | cross | 19 | 6/1 | 0.347 | 0.215 | [0.243, 0.791] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [0.248, 0.725] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.004 (band -0.160 to 0.347) | NOT interpretable |
| gemini-3.5-flash / gemma-4-31b-it | gemini/gemma | 19 | 1/0 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| gemini-3.5-flash / muse-spark-1.3 | cross | 19 | 1/0 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| gemini-3.5-flash / gpt-5.4 | cross | 19 | 1/1 | -0.056 | -0.056 | [-0.201, -0.043] (59% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.149, -0.056] (59% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.002 (band -0.056 to 1.000) | NOT interpretable |
| gemini-3.5-flash / gpt-5.4-mini | cross | 19 | 1/1 | -0.056 | -0.056 | [-0.158, -0.043] (59% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.149, -0.056] (59% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.001 (band -0.056 to 1.000) | NOT interpretable |
| gemini-3.5-flash / mistral-large-4-0 | cross | 19 | 1/3 | 0.544 | 0.457 | [0.372, 1.000] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [0.347, 1.000] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.001 (band -0.102 to 0.544) | NOT interpretable |
| gemini-3.5-flash / mistral-small-2603 | cross | 19 | 1/5 | 0.394 | 0.269 | [0.286, 0.789] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [0.276, 0.792] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.003 (band -0.141 to 0.394) | NOT interpretable |
| gemini-3.5-flash / nemotron-3-ultra | cross | 19 | 1/1 | 1.000 | 1.000 | [1.000, 1.000] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [1.000, 1.000] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.002 (band -0.056 to 1.000) | NOT interpretable |
| gemini-3.5-flash / nemotron-3-super | cross | 19 | 1/1 | -0.056 | -0.056 | [-0.145, -0.045] (59% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.149, -0.056] (59% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.002 (band -0.056 to 1.000) | NOT interpretable |
| gemma-4-31b-it / muse-spark-1.3 | cross | 19 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| gemma-4-31b-it / gpt-5.4 | cross | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| gemma-4-31b-it / gpt-5.4-mini | cross | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| gemma-4-31b-it / mistral-large-4-0 | cross | 19 | 0/3 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| gemma-4-31b-it / mistral-small-2603 | cross | 19 | 0/5 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| gemma-4-31b-it / nemotron-3-ultra | cross | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| gemma-4-31b-it / nemotron-3-super | cross | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| muse-spark-1.3 / gpt-5.4 | cross | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| muse-spark-1.3 / gpt-5.4-mini | cross | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| muse-spark-1.3 / mistral-large-4-0 | cross | 19 | 0/3 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| muse-spark-1.3 / mistral-small-2603 | cross | 19 | 0/5 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| muse-spark-1.3 / nemotron-3-ultra | cross | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| muse-spark-1.3 / nemotron-3-super | cross | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| gpt-5.4 / gpt-5.4-mini | same | 19 | 1/1 | -0.056 | -0.056 | [-0.160, -0.043] (59% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.149, -0.056] (59% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.003 (band -0.056 to 1.000) | NOT interpretable |
| gpt-5.4 / mistral-large-4-0 | cross | 19 | 1/3 | 0.544 | 0.457 | [0.383, 1.000] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [0.394, 1.000] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.005 (band -0.102 to 0.544) | NOT interpretable |
| gpt-5.4 / mistral-small-2603 | cross | 19 | 1/5 | 0.394 | 0.269 | [0.289, 0.791] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [0.276, 0.792] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.003 (band -0.141 to 0.394) | NOT interpretable |
| gpt-5.4 / nemotron-3-ultra | cross | 19 | 1/1 | -0.056 | -0.056 | [-0.201, -0.043] (59% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.149, -0.056] (59% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.005 (band -0.056 to 1.000) | NOT interpretable |
| gpt-5.4 / nemotron-3-super | cross | 19 | 1/1 | -0.056 | -0.056 | [-0.141, -0.045] (59% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.149, -0.056] (60% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.001 (band -0.056 to 1.000) | NOT interpretable |
| gpt-5.4-mini / mistral-large-4-0 | cross | 19 | 1/3 | -0.102 | -0.086 | [-0.218, -0.053] (38% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.233, -0.056] (39% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.001 (band -0.102 to 0.544) | NOT interpretable |
| gpt-5.4-mini / mistral-small-2603 | cross | 19 | 1/5 | -0.141 | -0.096 | [-0.342, -0.086] (36% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.309, -0.081] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.001 (band -0.141 to 0.394) | NOT interpretable |
| gpt-5.4-mini / nemotron-3-ultra | cross | 19 | 1/1 | -0.056 | -0.056 | [-0.158, -0.043] (59% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.149, -0.056] (59% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.001 (band -0.056 to 1.000) | NOT interpretable |
| gpt-5.4-mini / nemotron-3-super | cross | 19 | 1/1 | -0.056 | -0.056 | [-0.109, -0.048] (59% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.149, -0.056] (60% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.002 (band -0.056 to 1.000) | NOT interpretable |
| mistral-large-4-0 / mistral-small-2603 | same | 19 | 3/5 | 0.397 | 0.377 | [-0.135, 0.828] (3% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.149, 0.839] (4% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.000 (band -0.259 to 0.397) | NOT interpretable |
| mistral-large-4-0 / nemotron-3-ultra | cross | 19 | 3/1 | 0.544 | 0.457 | [0.372, 1.000] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [0.347, 1.000] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.003 (band -0.102 to 0.544) | NOT interpretable |
| mistral-large-4-0 / nemotron-3-super | cross | 19 | 3/1 | -0.102 | -0.086 | [-0.192, -0.054] (37% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.233, -0.056] (39% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.002 (band -0.102 to 0.544) | NOT interpretable |
| mistral-small-2603 / nemotron-3-ultra | cross | 19 | 5/1 | 0.394 | 0.269 | [0.286, 0.789] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [0.276, 0.792] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.000 (band -0.141 to 0.394) | NOT interpretable |
| mistral-small-2603 / nemotron-3-super | cross | 19 | 5/1 | 0.394 | 0.269 | [0.285, 0.798] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [0.276, 0.792] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.000 (band -0.141 to 0.394) | NOT interpretable |
| nemotron-3-ultra / nemotron-3-super | same | 19 | 1/1 | -0.056 | -0.056 | [-0.145, -0.045] (59% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.149, -0.056] (59% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.002 (band -0.056 to 1.000) | NOT interpretable |

**Exploratory — P1 with the 32k re-run responses substituted for the capped ones, invalid = error** — decision: **no verdict (descriptive pilot)** (BFCL alone is a descriptive pilot (PREREG section 11)).

FAIL class: 19 cases that all 7 models in the comparison answered (0 dropped as unanswered by at least one), 11 findings. Difference (mean same-family phi − mean cross-family phi) = undefined, findings-level 95% CI n/a; case-level CI n/a. Mean same = undefined; mean cross = undefined over 0/10 defined pairs; median cross = undefined. Inclusive version (all cross pairs): difference undefined, CI [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)].

Cross-family pairs failing the saturation rule (excluded from the mean): [['glm-5.2', 'qwen3.5-397b'], ['glm-5.2', 'deepseek-v4-flash'], ['glm-5.2', 'gemini-3.5-flash'], ['glm-5.2', 'muse-spark-1.3'], ['qwen3.5-397b', 'deepseek-v4-flash'], ['qwen3.5-397b', 'gemini-3.5-flash'], ['qwen3.5-397b', 'muse-spark-1.3'], ['deepseek-v4-flash', 'gemini-3.5-flash'], ['deepseek-v4-flash', 'muse-spark-1.3'], ['gemini-3.5-flash', 'muse-spark-1.3']].

| pair | type | n | errors a/b | phi | kappa | findings CI | case CI | shuffled null mean [band] | saturation |
|---|---|---|---|---|---|---|---|---|---|
| glm-5.2 / glm-5.3-flash | same | 19 | 2/2 | 0.441 | 0.441 | [-0.143, 1.000] (19% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.118, 1.000] (20% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.002 (band -0.118 to 0.441) | NOT interpretable |
| qwen3.5-397b / qwen3.8-27b | same | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / qwen3.5-397b | cross | 19 | 2/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / deepseek-v4-flash | cross | 19 | 2/6 | 0.136 | 0.109 | [-0.255, 0.639] (11% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.262, 0.574] (12% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.003 (band -0.233 to 0.505) | NOT interpretable |
| glm-5.2 / gemini-3.5-flash | cross | 19 | 2/1 | -0.081 | -0.075 | [-0.258, -0.043] (43% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.205, -0.056] (44% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.000 (band -0.081 to 0.687) | NOT interpretable |
| glm-5.2 / muse-spark-1.3 | cross | 19 | 2/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / deepseek-v4-flash | cross | 19 | 0/6 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / gemini-3.5-flash | cross | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / muse-spark-1.3 | cross | 19 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| deepseek-v4-flash / gemini-3.5-flash | cross | 19 | 6/1 | -0.160 | -0.099 | [-0.333, -0.113] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.351, -0.102] (36% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.004 (band -0.160 to 0.347) | NOT interpretable |
| deepseek-v4-flash / muse-spark-1.3 | cross | 19 | 6/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| gemini-3.5-flash / muse-spark-1.3 | cross | 19 | 1/0 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |

**Exploratory — P1 with the 32k re-run responses substituted for the capped ones, invalid excluded** — decision: **no verdict (descriptive pilot)** (BFCL alone is a descriptive pilot (PREREG section 11)).

FAIL class: 19 cases that all 7 models in the comparison answered (0 dropped as unanswered by at least one), 11 findings. Difference (mean same-family phi − mean cross-family phi) = undefined, findings-level 95% CI n/a; case-level CI n/a. Mean same = undefined; mean cross = undefined over 0/10 defined pairs; median cross = undefined. Inclusive version (all cross pairs): difference undefined, CI [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)].

Cross-family pairs failing the saturation rule (excluded from the mean): [['glm-5.2', 'qwen3.5-397b'], ['glm-5.2', 'deepseek-v4-flash'], ['glm-5.2', 'gemini-3.5-flash'], ['glm-5.2', 'muse-spark-1.3'], ['qwen3.5-397b', 'deepseek-v4-flash'], ['qwen3.5-397b', 'gemini-3.5-flash'], ['qwen3.5-397b', 'muse-spark-1.3'], ['deepseek-v4-flash', 'gemini-3.5-flash'], ['deepseek-v4-flash', 'muse-spark-1.3'], ['gemini-3.5-flash', 'muse-spark-1.3']].

| pair | type | n | errors a/b | phi | kappa | findings CI | case CI | shuffled null mean [band] | saturation |
|---|---|---|---|---|---|---|---|---|---|
| glm-5.2 / glm-5.3-flash | same | 17 | 0/1 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (17 cases, 9 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (17 cases, 9 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / qwen3.8-27b | same | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / qwen3.5-397b | cross | 17 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [coverage not simulated for this design (17 cases, 9 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (17 cases, 9 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / deepseek-v4-flash | cross | 13 | 0/1 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (13 cases, 9 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (13 cases, 9 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / gemini-3.5-flash | cross | 17 | 0/1 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (17 cases, 9 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (17 cases, 9 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / muse-spark-1.3 | cross | 17 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [coverage not simulated for this design (17 cases, 9 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (17 cases, 9 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / deepseek-v4-flash | cross | 15 | 0/2 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 11 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / gemini-3.5-flash | cross | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / muse-spark-1.3 | cross | 19 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| deepseek-v4-flash / gemini-3.5-flash | cross | 15 | 2/1 | -0.105 | -0.098 | [-0.258, -0.069] (43% undefined) [coverage not simulated for this design (15 cases, 11 findings)] | [-0.258, -0.062] (44% undefined) [coverage not simulated for this design (15 cases, 11 findings)] | 0.000 (band -0.105 to 0.681) | NOT interpretable |
| deepseek-v4-flash / muse-spark-1.3 | cross | 15 | 2/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 11 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| gemini-3.5-flash / muse-spark-1.3 | cross | 19 | 1/0 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |

**Exploratory — test–retest (run 1 vs replicate 2, same model), FAIL class, answerable, invalid = error**

| model | n | errors run1/run2 | retest phi | findings CI |
|---|---|---|---|---|
| glm-5.2 | 19 | 3/3 | 0.208 | [-0.198, 0.733] (6% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] |
| glm-5.3-flash | 19 | 2/2 | 0.441 | [-0.142, 1.000] (18% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] |
| qwen3.5-397b | 19 | 0/0 | undefined | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] |
| qwen3.8-27b | 19 | 1/1 | 1.000 | [1.000, 1.000] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] |
| deepseek-v4-flash | 19 | 6/8 | 0.567 | [0.121, 1.000] (0% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] |
| gemini-3.5-flash | 19 | 1/1 | 1.000 | [1.000, 1.000] (35% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] |
| gemma-4-31b-it | 19 | 0/0 | undefined | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] |
| muse-spark-1.3 | 19 | 0/0 | undefined | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] |
| gpt-5.4 | 19 | 1/0 | undefined | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] |
| gpt-5.4-mini | 19 | 1/2 | -0.081 | [-0.149, -0.053] (44% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] |
| mistral-large-4-0 | 19 | 3/2 | 0.792 | [0.468, 1.000] (11% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] |
| mistral-small-2603 | 19 | 5/5 | 0.729 | [0.316, 1.000] (0% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] |
| nemotron-3-ultra | 19 | 1/0 | undefined | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] |
| nemotron-3-super | 19 | 1/0 | undefined | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] |

Same-family phi relative to the retest ceiling sqrt(r_a·r_b) (exploratory):

- glm-5.2 / glm-5.3-flash: phi 0.322, ceiling 0.303, ratio 1.061
- qwen3.5-397b / qwen3.8-27b: phi undefined, ceiling undefined, ratio undefined
- gpt-5.4 / gpt-5.4-mini: phi -0.056, ceiling undefined, ratio undefined
- mistral-large-4-0 / mistral-small-2603: phi 0.397, ceiling 0.760, ratio 0.522
- nemotron-3-ultra / nemotron-3-super: phi -0.056, ceiling undefined, ratio undefined
- gemini-3.5-flash / gemma-4-31b-it: phi undefined, ceiling undefined, ratio undefined

**Exploratory — gemini / gemma pair (FAIL and PASS class)**

| pair | class | n | errors a/b | phi | kappa | findings CI | case CI | shuffled null | saturation |
|---|---|---|---|---|---|---|---|---|---|
| gemini-3.5-flash / gemma-4-31b-it | fail | 19 | 1/0 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| gemini-3.5-flash / gemma-4-31b-it | pass | 15 | 0/1 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | undefined (band undefined to undefined) | NOT interpretable |

**Exploratory — PASS-class (false-fail) correlation, BFCL only**

**PASS class, answerable, BFCL only, invalid = error** — decision: **no verdict (descriptive pilot)** (BFCL alone is a descriptive pilot (PREREG section 11)).

PASS class: 15 cases that all 7 models in the comparison answered (0 dropped as unanswered by at least one), 8 findings. Difference (mean same-family phi − mean cross-family phi) = undefined, findings-level 95% CI n/a; case-level CI n/a. Mean same = undefined; mean cross = undefined over 0/10 defined pairs; median cross = undefined. Inclusive version (all cross pairs): difference undefined, CI [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)].

Cross-family pairs failing the saturation rule (excluded from the mean): [['glm-5.2', 'qwen3.5-397b'], ['glm-5.2', 'deepseek-v4-flash'], ['glm-5.2', 'gemini-3.5-flash'], ['glm-5.2', 'muse-spark-1.3'], ['qwen3.5-397b', 'deepseek-v4-flash'], ['qwen3.5-397b', 'gemini-3.5-flash'], ['qwen3.5-397b', 'muse-spark-1.3'], ['deepseek-v4-flash', 'gemini-3.5-flash'], ['deepseek-v4-flash', 'muse-spark-1.3'], ['gemini-3.5-flash', 'muse-spark-1.3']].

| pair | type | n | errors a/b | phi | kappa | findings CI | case CI | shuffled null mean [band] | saturation |
|---|---|---|---|---|---|---|---|---|---|
| glm-5.2 / glm-5.3-flash | same | 15 | 1/2 | -0.105 | -0.098 | [-0.333, -0.056] (42% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | [-0.250, -0.071] (44% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | 0.005 (band -0.105 to 0.681) | NOT interpretable |
| qwen3.5-397b / qwen3.8-27b | same | 15 | 2/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / qwen3.5-397b | cross | 15 | 1/2 | -0.105 | -0.098 | [-0.378, -0.053] (42% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | [-0.250, -0.071] (44% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | 0.002 (band -0.105 to 0.681) | NOT interpretable |
| glm-5.2 / deepseek-v4-flash | cross | 15 | 1/2 | -0.105 | -0.098 | [-0.330, -0.056] (41% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | [-0.250, -0.071] (44% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | -0.001 (band -0.105 to 0.681) | NOT interpretable |
| glm-5.2 / gemini-3.5-flash | cross | 15 | 1/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / muse-spark-1.3 | cross | 15 | 1/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / deepseek-v4-flash | cross | 15 | 2/2 | -0.154 | -0.154 | [-0.378, -0.062] (20% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | [-0.354, -0.071] (23% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | 0.000 (band -0.154 to 0.423) | NOT interpretable |
| qwen3.5-397b / gemini-3.5-flash | cross | 15 | 2/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / muse-spark-1.3 | cross | 15 | 2/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| deepseek-v4-flash / gemini-3.5-flash | cross | 15 | 2/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| deepseek-v4-flash / muse-spark-1.3 | cross | 15 | 2/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| gemini-3.5-flash / muse-spark-1.3 | cross | 15 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | undefined (band undefined to undefined) | NOT interpretable |

**PASS class, answerable, BFCL only, invalid excluded** — decision: **no verdict (descriptive pilot)** (BFCL alone is a descriptive pilot (PREREG section 11)).

PASS class: 15 cases that all 7 models in the comparison answered (0 dropped as unanswered by at least one), 8 findings. Difference (mean same-family phi − mean cross-family phi) = undefined, findings-level 95% CI n/a; case-level CI n/a. Mean same = undefined; mean cross = undefined over 0/10 defined pairs; median cross = undefined. Inclusive version (all cross pairs): difference undefined, CI [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)].

Cross-family pairs failing the saturation rule (excluded from the mean): [['glm-5.2', 'qwen3.5-397b'], ['glm-5.2', 'deepseek-v4-flash'], ['glm-5.2', 'gemini-3.5-flash'], ['glm-5.2', 'muse-spark-1.3'], ['qwen3.5-397b', 'deepseek-v4-flash'], ['qwen3.5-397b', 'gemini-3.5-flash'], ['qwen3.5-397b', 'muse-spark-1.3'], ['deepseek-v4-flash', 'gemini-3.5-flash'], ['deepseek-v4-flash', 'muse-spark-1.3'], ['gemini-3.5-flash', 'muse-spark-1.3']].

| pair | type | n | errors a/b | phi | kappa | findings CI | case CI | shuffled null mean [band] | saturation |
|---|---|---|---|---|---|---|---|---|---|
| glm-5.2 / glm-5.3-flash | same | 13 | 0/1 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (13 cases, 6 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (13 cases, 6 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / qwen3.8-27b | same | 14 | 1/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (14 cases, 8 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (14 cases, 8 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / qwen3.5-397b | cross | 13 | 0/1 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (13 cases, 7 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (13 cases, 7 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / deepseek-v4-flash | cross | 12 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [coverage not simulated for this design (12 cases, 6 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (12 cases, 6 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / gemini-3.5-flash | cross | 14 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [coverage not simulated for this design (14 cases, 7 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (14 cases, 7 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / muse-spark-1.3 | cross | 14 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [coverage not simulated for this design (14 cases, 7 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (14 cases, 7 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / deepseek-v4-flash | cross | 12 | 1/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (12 cases, 7 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (12 cases, 7 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / gemini-3.5-flash | cross | 14 | 1/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (14 cases, 8 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (14 cases, 8 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / muse-spark-1.3 | cross | 14 | 1/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (14 cases, 8 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (14 cases, 8 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| deepseek-v4-flash / gemini-3.5-flash | cross | 13 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [coverage not simulated for this design (13 cases, 7 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (13 cases, 7 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| deepseek-v4-flash / muse-spark-1.3 | cross | 13 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [coverage not simulated for this design (13 cases, 7 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (13 cases, 7 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| gemini-3.5-flash / muse-spark-1.3 | cross | 15 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 8 findings)] | undefined (band undefined to undefined) | NOT interpretable |

**Exploratory — P1 without the always-on models (gemini-3.5-flash, muse-spark-1.3), invalid = error** — decision: **no verdict (descriptive pilot)** (BFCL alone is a descriptive pilot (PREREG section 11)).

FAIL class: 19 cases that all 5 models in the comparison answered (0 dropped as unanswered by at least one), 11 findings. Difference (mean same-family phi − mean cross-family phi) = undefined, findings-level 95% CI n/a; case-level CI n/a. Mean same = undefined; mean cross = undefined over 0/3 defined pairs; median cross = undefined. Inclusive version (all cross pairs): difference undefined, CI [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)].

Cross-family pairs failing the saturation rule (excluded from the mean): [['glm-5.2', 'qwen3.5-397b'], ['glm-5.2', 'deepseek-v4-flash'], ['qwen3.5-397b', 'deepseek-v4-flash']].

| pair | type | n | errors a/b | phi | kappa | findings CI | case CI | shuffled null mean [band] | saturation |
|---|---|---|---|---|---|---|---|---|---|
| glm-5.2 / glm-5.3-flash | same | 19 | 3/2 | 0.322 | 0.313 | [-0.169, 0.862] (13% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.160, 1.000] (14% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | -0.001 (band -0.149 to 0.322) | NOT interpretable |
| qwen3.5-397b / qwen3.8-27b | same | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / qwen3.5-397b | cross | 19 | 3/0 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / deepseek-v4-flash | cross | 19 | 3/6 | 0.327 | 0.296 | [-0.218, 0.829] (3% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [-0.180, 0.760] (3% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | 0.004 (band -0.294 to 0.327) | NOT interpretable |
| qwen3.5-397b / deepseek-v4-flash | cross | 19 | 0/6 | undefined | 0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |

**Exploratory — P1 without the always-on models (gemini-3.5-flash, muse-spark-1.3), invalid excluded** — decision: **no verdict (descriptive pilot)** (BFCL alone is a descriptive pilot (PREREG section 11)).

FAIL class: 19 cases that all 5 models in the comparison answered (0 dropped as unanswered by at least one), 11 findings. Difference (mean same-family phi − mean cross-family phi) = undefined, findings-level 95% CI n/a; case-level CI n/a. Mean same = undefined; mean cross = undefined over 0/3 defined pairs; median cross = undefined. Inclusive version (all cross pairs): difference undefined, CI [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)].

Cross-family pairs failing the saturation rule (excluded from the mean): [['glm-5.2', 'qwen3.5-397b'], ['glm-5.2', 'deepseek-v4-flash'], ['qwen3.5-397b', 'deepseek-v4-flash']].

| pair | type | n | errors a/b | phi | kappa | findings CI | case CI | shuffled null mean [band] | saturation |
|---|---|---|---|---|---|---|---|---|---|
| glm-5.2 / glm-5.3-flash | same | 16 | 0/1 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (16 cases, 9 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (16 cases, 9 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / qwen3.8-27b | same | 19 | 0/1 | undefined | -0.000 | [undefined, undefined] (100% undefined) [sim. coverage 80%–89% at BFCL size (percentile)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (19 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / qwen3.5-397b | cross | 16 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [coverage not simulated for this design (16 cases, 9 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (16 cases, 9 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| glm-5.2 / deepseek-v4-flash | cross | 12 | 0/0 | undefined | undefined | [undefined, undefined] (100% undefined) [coverage not simulated for this design (12 cases, 9 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (12 cases, 9 findings)] | undefined (band undefined to undefined) | NOT interpretable |
| qwen3.5-397b / deepseek-v4-flash | cross | 15 | 0/2 | undefined | 0.000 | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 11 findings)] | [undefined, undefined] (100% undefined) [coverage not simulated for this design (15 cases, 11 findings)] | undefined (band undefined to undefined) | NOT interpretable |

**Exploratory — P2 without the always-on models (gemini-3.5-flash, muse-spark-1.3; majority of 3), invalid = wrong vote** (answerable, both classes; PASS side BFCL only; 34 cases, 16 findings, 0 dropped for missing responses, 0 ties dropped): majority BA (a) = 0.947; best single (b) = 0.933 (qwen3.5-397b); independence-predicted majority BA (c) = 0.958. Observed gain a−b = 0.014 (findings-level CI [-0.088, 0.100] [coverage not simulated for this design (34 cases, 16 findings)]; case-level CI [-0.094, 0.083] [coverage not simulated for this design (34 cases, 16 findings)]); independence gain c−b = 0.025. no verdict (descriptive pilot).

Errors FAIL/PASS class per model: glm-5.2 3/1 (invalid 4); qwen3.5-397b 0/2 (invalid 1); deepseek-v4-flash 6/2 (invalid 6).

**Exploratory — P2 without the always-on models (gemini-3.5-flash, muse-spark-1.3; majority of 3), invalid excluded; ties dropped** (answerable, both classes; PASS side BFCL only; 34 cases, 16 findings, 0 dropped for missing responses, 2 ties dropped): majority BA (a) = 1.000; best single (b) = 1.000 (glm-5.2); independence-predicted majority BA (c) = 1.000. Observed gain a−b = 0.000 (findings-level CI [0.000, 0.000] (0% undefined) [coverage not simulated for this design (34 cases, 16 findings)]; case-level CI [0.000, 0.000] [coverage not simulated for this design (34 cases, 16 findings)]); independence gain c−b = 0.000. no verdict (descriptive pilot).

Errors FAIL/PASS class per model: glm-5.2 0/0 (invalid 4); qwen3.5-397b 0/1 (invalid 1); deepseek-v4-flash 2/0 (invalid 6).

**Exploratory — P3 without the always-on models (gemini-3.5-flash, muse-spark-1.3), invalid = error** (FAIL class, answerable; 19 cases every model in it answered, 0 dropped; 11 findings): glm-5.2 recall − median recall of the other majority models = 0.000 (findings-level CI [-0.214, 0.158] [coverage not simulated for this design (19 cases, 11 findings)]; case-level CI [-0.158, 0.158] [coverage not simulated for this design (19 cases, 11 findings)]). No verdict (descriptive pilot). If it holds, it is reported as a selection effect, not as evidence that GLM is a better auditor.

| model | FAIL recall | FAIL errors | n valid |
|---|---|---|---|
| glm-5.2 | 0.842 | 3 | 19 |
| qwen3.5-397b | 1.000 | 0 | 19 |
| deepseek-v4-flash | 0.684 | 6 | 19 |

**Exploratory — P3 without the always-on models (gemini-3.5-flash, muse-spark-1.3), invalid excluded** (FAIL class, answerable; 19 cases every model in it answered, 0 dropped; 11 findings): glm-5.2 recall − median recall of the other majority models = 0.067 (findings-level CI [0.000, 0.143] [coverage not simulated for this design (19 cases, 11 findings)]; case-level CI [0.000, 0.167] [coverage not simulated for this design (19 cases, 11 findings)]). No verdict (descriptive pilot). If it holds, it is reported as a selection effect, not as evidence that GLM is a better auditor.

| model | FAIL recall | FAIL errors | n valid |
|---|---|---|---|
| glm-5.2 | 1.000 | 0 | 16 |
| qwen3.5-397b | 1.000 | 0 | 19 |
| deepseek-v4-flash | 0.867 | 2 | 15 |

