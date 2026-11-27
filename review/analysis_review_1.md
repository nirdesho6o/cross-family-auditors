<!-- Outside review of analysis/, verbatim: final reply of Claude Code session acd8c018-3b80-475f-bf11-41cb140e296d, 2026-11-27T07:11:58.460Z. Nothing below this comment was edited. Finding-to-commit mapping: see the 2026-11-27 conversation / git log. -->

I found six defects in analysis/ that should be fixed before the real run, plus several gaps against PREREG/§11. I did not create `analysis/APPROVED_REAL_RUN` (confirmed absent), and no response files were read.

**Tests:** 387 passed and 27 failed. All 27 failures are `test_no_text_overlap` on DeepSWE cases, because the leakage allowlist only covers BFCL. That doesn't block the BFCL pilot, but it does block the confirmatory run.

**One side effect you should know about:** running the leakage tests rewrote `results/leakage_overlaps.json` (it's written when the tests finish). That file isn't tracked in git, so the previous version can't be recovered; it now includes DeepSWE overlaps.

## Defects (each has a test in `tests/test_analysis_review.py` that currently fails for exactly this reason)
1. **`analysis/data.py:91-100`: DeepSWE cases are silently marked not answerable.** `answerability_final.jsonl` only has the 44 BFCL cases, and the check at line 94 only runs for BFCL. In the confirmatory BFCL+DeepSWE run, every DeepSWE case would quietly drop out of the main (answerable) population.
2. **`analysis/prereg.py:126-128`: a CI with no defined resamples gives "supported".** If every resample is undefined, the bounds are NaN, so `lo <= 0 <= hi` is False and the code goes on to issue supported, partially supported or not supported.
3. **`analysis/report.py:98` (also `:227-233`): pilot mode isn't enforced by the data.** "No verdicts" only holds because `pilot=True` is the default. Calling `build(..., pilot=False)` on BFCL-only data does issue verdicts. Pilot mode should be set from the benchmarks actually loaded.
4. **`analysis/data.py:72-73`: duplicate records are resolved silently.** When there are two `ok` records for the same model, case, prompt, settings and replicate, the last one wins with no warning. This matters because the dry-run responses were reused in the main run; the loader should refuse duplicates.
5. **`analysis/report.py:121, 165, 197`: exclude-invalid is missing from three P1 results.** §11 (2026-11-25 (b), 2026-11-26 (c)) requires the exclude-invalid analysis alongside every P1 result. It's missing for the all-cases P1, the 32k-substituted P1 and the without-always-on P1.
6. **`analysis/report.py:119-121`: all-cases P1 is filed under "Pre-registered secondaries".** PREREG §7 lists "all cases vs answerable cases only" as exploratory.

## Gaps against PREREG/§11/DESIGN
7. **The BCa rule from §11 isn't implemented.** There's no BCa code, and nothing re-simulates coverage at the actual BFCL+DeepSWE size; `coverage_study.py:318` uses fixed sizes. The coverage note in `report.py:92-95` uses 16 findings / about 24 FAIL cases. The real answerable FAIL class is smaller: BFCL has only 12 FAIL findings in total.
8. **`analysis/report.py:186-194`: DeepSWE PASS cases would be included in confirmatory mode.** Neither the PASS-class P1 nor the gemini/gemma pair filters to BFCL. DESIGN §7.4 says DeepSWE PASS-class is not analysed.
9. **`analysis/report.py:196-197`: majority vote isn't recomputed without the always-on models.** DESIGN §9 says every primary *and majority-vote* result is computed with and without them; only P1 is.
10. **`analysis/prereg.py:79`: the cross-family mean silently drops pairs in some resamples.** Inside a resample, any cross pair whose phi is undefined is left out, so the denominator changes from resample to resample. How often this happens isn't reported, and `INTERPRETATIONS` doesn't declare it.
11. **`analysis/prereg.py:45-49, 78`: pairs are computed on different case sets.** Each pair uses only the cases both of its models answered, so the same-family and cross-family means can rest on different cases (Gemini, for example, answered across several days). DESIGN §9 says comparisons use the cases every model in the comparison answered. Either change the code or record this as a builder's reading.
12. **`analysis/prereg.py:122-123`: §11's refute rule overrides §7 without being flagged.** §7 refutes on a point estimate below 0.05 only when the CI includes 0. The code follows §11 and refutes below 0.05 even when the CI excludes 0. `INTERPRETATIONS` states this rule but doesn't flag it as a change from §7.
13. **`analysis/prereg.py:142-154` with `core.py:233`: the two sides of P2's exclude-invalid comparison use different voting rules.** The observed majority is taken over valid votes only, but the independence prediction still assumes all 5 models vote and 3 are needed.
14. **`analysis/report.py:135` and `prereg.py:166-173`: missing secondaries for P2 and P3.** P3 has no exclude-invalid version (PREREG §4 asks for one). P2 and P3 have no case-level CI (§5 asks for case-level as secondary). Neither reports error counts (§8).
15. **`analysis/report.py:141-145`: the per-model table isn't in PREREG and isn't labelled exploratory.** It's also missing the DESIGN §7.4 items: CIs on the per-model numbers, false-fail rate per control stratum, and pooled phi/kappa.
16. **Minor:**
    - `prereg.py:161`: `argmax` picks the wrong model when a balanced accuracy is NaN.
    - `data.py:91`: the answerability file isn't checked against the sha256 in `answerability_final.meta.json`.

**Label leakage:** none found. `auditors/prompt.py:25-26` builds the prompt from the instructions and submission only, and analysis/ never touches anything model-facing. The joins between responses, cases and labels check out: the new test confirms 44 cases with 34 answerable, matching `final_label == "yes"`, with labels and findings matching `cases.jsonl` case by case.

**Tests added** in `tests/test_analysis_review.py`:
- **Passing:** thresholds match §11, the 2 same-family and 10 cross-family pairs, cross-pair saturation held fixed in the bootstrap, the answerability and label joins on real case files with an empty responses file, and no ties in primary P2.
- **Expected failures (6):** one per defect above. Each is marked to fail now and will be flagged as soon as its fix lands, so remove the marker then.
