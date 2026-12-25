# Do AI auditors from the same model family miss the same flaws?

When language models act as auditors, judging from a task's instructions and a submission whether
that submission deserves credit, **are their mistakes more correlated within a model family than
across families?** If same-family auditors share blind spots, a second auditor from the same family
adds less independent checking than it appears to, and auditor ensembles are less independent than
they look.

The cases are grader-defect findings published by Tokenless (see [Attribution](#attribution)): known
incorrect-accepted and correct-rejected verdicts, plus controls. Each auditor sees only the task
instructions and the submission and answers `VERDICT: PASS` or `VERDICT: FAIL`. Errors are compared
with the findings' intended verdicts, and error correlation (phi, kappa) is compared within and across
families. See [DESIGN.md](DESIGN.md) for the full design and [PREREG.md](PREREG.md) for the
pre-registration.

## Status

- **Pre-registered.** [PREREG.md](PREREG.md) was committed before any full run (tag `prereg-v1`,
  commit `16e2271`). The only earlier model calls were an access check and a 5-case dry run.
- **Deviations** are recorded, dated, in PREREG.md §11. The analysis thresholds and rules were added
  there before any accuracy was computed (tag `thresholds-v1`, commit `8a3225e`).
- **Runs.** BFCL (44 scorable cases) has been run on every model in PREREG §3, with gemini-3.5-flash
  as the §3 pre-registered Gemini fallback. The exploratory
  second replicate of gemini-3.5-flash was still in progress when this README was written (free-tier
  daily quota). DeepSWE (71 scorable cases) has not been run. BFCL on its own is a descriptive pilot.
- **Real-data analysis is locked.** `python3 -m analysis.report --real` refuses to run unless
  `analysis/APPROVED_REAL_RUN` exists, which only the author creates, and unless every
  `results/raw*.jsonl` matches the SHA-256 manifest in `results/raw_manifest.json`. No accuracy or
  correlation results on real data are published in this repository yet.
- **Temporary cron job.** An hourly crontab line restarts the gemini-3.5-flash DeepSWE run
  (`scripts/deepswe_daily.py`) after a reboot. **Remove it** (`crontab -e`) once
  `python3 scripts/deepswe_daily.py --status` shows 71/71 for both gemini-3.5-flash replicates.
- An independent review of the analysis code is in [review/analysis_review_1.md](review/analysis_review_1.md).

## Layout

| path | contents |
|---|---|
| `data/cases.jsonl` | case table: instructions rebuilt at the pinned benchmark commits, submissions and labels from envcheck-findings |
| `data/envcheck-findings` | git submodule, tokenless-ai/envcheck-findings @ `12d4d09` (read only) |
| `data/answerability*.jsonl` | answerability check of each case (see `review/answerability_check.md`) |
| `auditors/` | prompt template, verdict parser, and the resumable, cached runner |
| `config/models.json` | model IDs, endpoints, and sampling and reasoning settings |
| `analysis/` | pre-registered analyses (P1–P3), report builder, synthetic data, coverage study |
| `results/raw*.jsonl` | append-only raw model responses, cached by (model, case, prompt hash, settings hash, replicate) |
| `scripts/` | case building, access checks, leakage and provenance checks |
| `tests/` | leakage, parser, runner and analysis tests |

## Reproducing

Requirements: Python 3.12, `numpy` (1.26) and `pytest` (7.4). `scripts/diff_bfcl_loader.py` also needs
BFCL's `bfcl_eval` package installed in a separate virtualenv.

```bash
git clone --recurse-submodules https://github.com/nirdesho6o/cross-family-auditors.git
cd cross-family-auditors

# 1. Benchmark sources at the pinned commits (instruction text is read with `git show <pin>:<path>`)
mkdir -p cache/src
git clone https://github.com/ShishirPatil/gorilla cache/src/gorilla
git -C cache/src/gorilla checkout 6ea57973c7a6097fd7c5915698c54c17c5b1b6c8
git clone https://github.com/datacurve-ai/deep-swe cache/src/deep-swe
git -C cache/src/deep-swe checkout 0b9fabbb63b9104d678fe965e1632f2dd9eaa2ea

# 2. Rebuild the case table (no model calls); compare with the committed data/cases.jsonl
python3 -I scripts/build_cases.py

# 3. Tests, scoped to BFCL (unscoped, the DeepSWE leakage tests fail until its leakage allowlist is reviewed)
LEAK_BENCHMARKS=bfcl python3 -m pytest -q tests/ --junitxml=leakage.xml

# 4. Model runs. API keys are read from the environment or a local .env (never committed):
#    ADAPTION_API_KEY, META_API_KEY, GEMINI_API_KEY
python3 -m auditors.run --models glm-5.2 --benchmark bfcl --dry   # render prompts only, no calls
python3 -m auditors.run --models glm-5.2 --benchmark bfcl         # resumes from results/raw.jsonl

# 5. Checks on the stored records
python3 scripts/check_sent_prompts_leakage.py leakage.xml results/raw.jsonl results/raw_rep2.jsonl results/raw_cap32k.jsonl
python3 scripts/check_run_provenance.py

# 6. Analysis on planted-answer synthetic data (the real-data report is locked; see Status)
python3 -m analysis.report --synthetic
```

Model outputs are not deterministic, even at temperature 0, and the hosted models may change or be
withdrawn. A re-run will therefore not reproduce `results/raw*.jsonl` byte for byte. The stored
responses are the record the analysis uses.

## Attribution

**Findings data.** The cases, submissions and labels come from
[tokenless-ai/envcheck-findings](https://github.com/tokenless-ai/envcheck-findings) at commit
[`12d4d09`](https://github.com/tokenless-ai/envcheck-findings/tree/12d4d094ef61c4898c16d18ebcc17beafce86035)
(branch `post/2026-10-grader-defects`), © 2026 Tokenless, licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (the repository's code is MIT). The
submodule is used read only. `data/cases.jsonl` adapts this data: it selects findings, extracts
submissions and adds rebuilt task instructions. The labels are Tokenless's `intended_verdict`,
unchanged.

**Benchmark sources used to rebuild task instructions.** The license was checked in each repository's
`LICENSE` file at the pinned commit:

| benchmark | source | pinned commit | license |
|---|---|---|---|
| BFCL v4 (Berkeley Function Calling Leaderboard) | [ShishirPatil/gorilla](https://github.com/ShishirPatil/gorilla), `berkeley-function-call-leaderboard/` | [`6ea5797`](https://github.com/ShishirPatil/gorilla/tree/6ea57973c7a6097fd7c5915698c54c17c5b1b6c8) | [Apache-2.0](https://github.com/ShishirPatil/gorilla/blob/6ea57973c7a6097fd7c5915698c54c17c5b1b6c8/LICENSE) |
| DeepSWE | [datacurve-ai/deep-swe](https://github.com/datacurve-ai/deep-swe), `tasks/*/instruction.md` | [`0b9fabbb`](https://github.com/datacurve-ai/deep-swe/tree/0b9fabbb63b9104d678fe965e1632f2dd9eaa2ea) | [Apache-2.0](https://github.com/datacurve-ai/deep-swe/blob/0b9fabbb63b9104d678fe965e1632f2dd9eaa2ea/LICENSE) |

The envcheck-findings METHOD.md files list the same licenses (BFCL v4: Apache-2.0; deepswe 0b9fabbb:
Apache-2.0). The task instructions in `data/cases.jsonl`, and any model responses that quote them,
come from these repositories. BFCL instructions were rebuilt with the same preprocessing that
`bfcl_eval.utils.load_dataset_entry` applies at the pin; DeepSWE instructions are the
`instruction.md` files unchanged. A copy of the Apache License 2.0 is in
[LICENSES/Apache-2.0.txt](LICENSES/Apache-2.0.txt). The Terminal-Bench cases in the table have no
instruction text and are not run.

DeepSWE tasks are built on third-party open-source projects (for example fastapi and httpx). Any code
from those projects that appears in a submission or patch keeps its own project's license. Those
licenses were not checked individually.

## License

- **Code** (everything except the material listed below): MIT, see [LICENSE](LICENSE).
- **Findings-derived data** (`data/cases.jsonl` labels, submissions and finding metadata): CC BY 4.0,
  from Tokenless (see Attribution).
- **Benchmark instruction text** (BFCL, DeepSWE): Apache-2.0, from their authors (see Attribution).
- **Model responses** in `results/` were produced by third-party hosted models under their providers'
  terms.
