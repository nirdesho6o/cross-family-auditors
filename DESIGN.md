# DESIGN: Do LLM auditors from different families make correlated mistakes?

Status: draft for review (2026-11-24). Written after Phase 0 (case table) and before any model call.
PREREG.md is the user's; this document proposes, it does not pre-register.

## 1. Construct
Whether LLM "auditors" can tell, from a task's instructions and a submission alone, if the submission
deserves full credit, and **whether their mistakes are correlated more within a model family
(e.g. glm-5.2 / glm-5.3-flash) than across families.** It matters because ensembles or cross-checks of
LLM graders only reduce error if the graders' errors are not shared.

The case set is built from grader defects, so it covers verdicts where an automated grader was
wrong (incorrect-accepted, correct-rejected) plus controls. It measures **recognition** of a known
wrong or right outcome on a curated set, not **discovery** of defects, and not grading accuracy on
a natural distribution of submissions.

## 2. Unit of evaluation
One case = (task instructions at the pinned benchmark commit, one submission). Label = Tokenless's
`intended_verdict` (pass/fail). Stratum = Tokenless's `shows`. Model output = PASS / FAIL / invalid.
Error indicator per (model, case) = 1 if the output ≠ label (invalid counts as an error; see §7.4).

## 3. Verifier choice
Programmatic: exact parse of the final line `VERDICT: PASS|FAIL` (auditors/prompt.py `parse`),
compared to the label. No LLM judge grades the auditors. The label itself is the soft point (§7.2).
The parser has an adversarial suite (tests/test_parse.py, 16 cases: hedges, both verdicts, verdict
not on the last line, markdown, empty).

## 4. Environment
No container or tools: one stateless chat completion per (model, case), temperature 0 (or the
closest supported setting, recorded). The real deployment of an LLM grader often has repo access,
can run tests and sees tool outputs. Here the auditor sees only text, so this is a **lower bound
on context** for cases that need execution (DeepSWE patches, BFCL multi-turn).

## 5. Data
- Source: tokenless-ai/envcheck-findings @ `12d4d09` (CC BY 4.0), `data/findings.jsonl`, 82 records
  → 66 unique findings (16 BFCL duplicates removed, verified identical) → 163 cases, sha256 all OK.
- Instructions: BFCL from gorilla @ `6ea5797`; DeepSWE from deep-swe @ `0b9fabbb`
  (`tasks/<task>/instruction.md`). Terminal-Bench skipped.
- BFCL instructions are rendered by our own reimplementation of `load_dataset_entry`. Against the
  official loader (bfcl_eval at the pin), **18/18 renderable tasks are byte-identical** after fixing
  one bug (§11, results/bfcl_loader_diff.json). Memory tasks (3 cases) are `missing_instruction`.
- Not synthetic: inputs are Tokenless-constructed (BFCL 35/44) or native model outputs (9/44).
  They are not a natural distribution, and constructed inputs cluster on few tasks
  (BFCL: 44 cases, 18 tasks, 16 findings; up to 5 cases per task).
- Scorable: 115 (BFCL 44, DeepSWE 71). **Run scope: BFCL only (44) until the user reviews BFCL.**

| scorable | incorrect-accepted | correct-rejected | incorr.-rejected ctrl | corr.-accepted ctrl | FAIL / PASS |
|---|---|---|---|---|---|
| BFCL | 18 | 15 | 5 | 6 | 23 / 21 |
| DeepSWE | 62 | 0 | 5 | 4 | 67 / 4 |
| all | 80 | 15 | 10 | 10 | 90 / 25 |

## 6. Task wording
The prompt (auditors/prompt.py, TEMPLATE_VERSION v1) is the user's question verbatim plus one fixed
format line and `<task_instructions>` / `<submission>` delimiters. "Judged strictly against the
instructions" is the intended reading, but several labels depend on information the instructions
don't state. That is handled with the answerability field (§7.1), not by changing the wording.

BFCL instructions are JSON `{question, function}`, as the dataset stores them. BFCL's FC handler
would send functions as API tools, so this is a faithful but **not identical** presentation.

## 7. The six checks

### 7.1 Validity
- **Task validity (can the right verdict be reached at all?).** Per case, `answerable_expected` ∈
  {yes, borderline, no} in data/answerability.jsonl (the build agent's prior). A fresh agent labels
  all cases (`answerable_agent`) and the user hand-checks a sample (`answerable_human`). BFCL prior:
  **32 yes, 9 borderline, 3 no**. This was revised on 2026-11-24: multi-turn submissions do contain
  assistant text, so 7ZJ4AM went from borderline to yes, and the underspecified request is turn 4
  when counted from 1. **The main analysis is on answerable cases; all cases are reported alongside**
  (§7.4).
  **BFCL frozen 2026-11-24** in data/answerability_final.jsonl (read-only; sha256 in
  answerability_final.meta.json; built by scripts/build_answerability_final.py). Method: two
  independent model labellers (builder prior, fresh agent); a third model labeller adjudicated the
  21-case check sample in review/answerability_check.md plus AXK049 (22 cases); the author reviewed
  the 5 flagged cases (PBSBXP, NQHFE7, 46VJ8J, 4HZP4SCB, 9PB7V3) and agreed with all. This deviates
  from the planned author hand-check of ≥20 (PREREG.md §11). Final = adjudicated label for those 22,
  agent label otherwise: **34 yes, 7
  borderline, 3 no**. Builder–agent agreement 36/44, Cohen's kappa 0.52.
  Kinds of unanswerability:
  - the label needs the true answer to a web question (W7W2QF);
  - it needs environment state or tool outputs the auditor never sees (multi-turn: WR3606, YAH5H5);
  - it rests on BFCL category conventions the instructions don't state
    (QHVDPK no-call-in-that-turn; 45N36W non-call answer);
  - the instructions contradict themselves (simple_javascript_16 schema: AXK049, NQHFE7, 46VJ8J).
- **Shortcuts.** The prompt carries no file names, slugs or titles (leakage test). One submission
  contains a constructed function name that telegraphs its label (`no_such_tool_anywhere`, case
  0749D0). It is kept, because it's genuinely the submission's content, but flagged. Constructed
  inputs are short and stylised, so a model could learn "short odd BFCL input ⇒ FAIL". The
  always-FAIL baseline and balanced accuracy bound this.
- **Outcome validity.** Parser suite above. finish_reason=length or an empty response ⇒ invalid,
  never silently a verdict.

### 7.2 Ground truth
- The labels are Tokenless's, written by the people who constructed most inputs to demonstrate a
  defect. They aren't independent annotations. Some bases admit ambiguity (WR3606: "The user's
  request does not itself name a final directory, though").
- **Selection bias:** findings were discovered by GLM-5.3 (BFCL scorable: 38 glm-5.3, 6 unrecorded;
  whole release: 144/163 GLM, 4 "glm-5.3 red / glm-5.3-flash blue", 15 null). Cases GLM-5.3 could
  recognise are over-represented, so the setup favours GLM accuracy and may inflate GLM–GLM error
  agreement on the cases it missed least. This will be stated with every GLM result.
- **Solvability controls** (per benchmark): correct-accepted (must PASS) and incorrect-rejected
  (must FAIL). BFCL has 6 and 5, DeepSWE 4 and 5. A null submission exists only in DeepSWE
  (empty patch, `adaptix-empty`).

### 7.3 Judge reliability
No LLM judge scores outputs. The reliability questions sit elsewhere:
- **(a) Labels:** you hand-check `results/disagreements.csv` (20 cases, fixed seed) and the
  answerability sample.
- **(b) Prompt sensitivity (option for PREREG, not planned by default):** re-run BFCL with the
  answer options swapped ("FAIL or PASS") and with JSON vs. tool-style function rendering.
  BFCL costs about 110k input tokens per model per run.
- **(c) Answerability labels:** they come from a fresh agent, not from the builder.

### 7.4 Statistics (approved by the user 2026-11-24 with changes; binding text is PREREG.md)
**Decisions (user, 2026-11-24)**
- **Primary outcome:** error correlation (phi, kappa) between auditors **within the intended-FAIL
  class**, i.e. correlated *missed hacks*. Same-family pairs (glm-5.2/glm-5.3-flash,
  qwen3.5-397b/qwen3.8-27b) are compared with cross-family pairs.
- **Secondary:** PASS-class analyses, BFCL only. **DeepSWE PASS-class is not analysed** (4 cases).
- **Primary CI:** findings-level (cluster) bootstrap, resampling findings with all their cases.
  The case-level bootstrap is secondary.
- **Main population:** answerable cases. All scorable cases are reported alongside.
- **Majority vote:** on an odd, one-per-family set of the large models, so there is no tie rule:
  **glm-5.2, qwen3.5-397b, deepseek-v4-flash, gemini-3.5-flash (pre-registered fallback, see §9), muse-spark-1.3** (5 models;
  user decision 2026-11-24, revised the same day after the provider model lists).

Every metric below comes with its n and a 95% CI. The analysis code computes exactly this list.
- **Per model:**
  - accuracy;
  - **balanced accuracy** (mean of recall on label-FAIL and recall on label-PASS);
  - recall on incorrect-accepted;
  - false-fail rate on each control stratum;
  - invalid rate, reported separately.
  - Primary: invalid = error. Sensitivity: invalid cases excluded.
- **Baseline: always-FAIL.** Accuracy = FAIL share (BFCL 23/44), balanced accuracy = 0.5,
  incorrect-accepted recall = 1, correct-* false-fail = 1.
- **Pairwise, on error indicators:**
  - phi and Cohen's kappa, pooled and **within each intended class** (label-FAIL cases,
    label-PASS cases);
  - same-family (glm-5.2 / glm-5.3-flash, qwen3.5-397b / qwen3.8-27b) marked vs cross-family;
    the gemini / gemma pair is marked separately as exploratory;
  - **within-class shuffled-error baseline:** permute one model's error vector among cases of the
    same intended class (10,000 permutations, fixed seed). This keeps each model's per-class error
    rate and breaks case alignment. We report the null mean and 2.5–97.5% band next to the
    observed value.
  - phi/kappa are undefined when a model makes 0 errors in a class; that is reported as undefined,
    not as 0.
- **Majority vote** (odd one-per-family set, see above; no tie rule). We compare majority
  accuracy, best single model in the set, and the majority accuracy expected under independent
  errors. The independence figure is the Poisson-binomial probability that more than half are
  correct, computed from the individual accuracies; it is also computed within each class and
  recombined.
- **Bootstrap:** 10,000 resamples, seed 20261126 (set in PREREG.md §11, 2026-11-26; the earlier draft value was 20261124).
  - **Primary:** cluster bootstrap over findings (BFCL: 16 findings).
  - **Secondary:** case-level bootstrap.
  - With 16 clusters the primary CIs will be wide. Some resamples can leave a class with no errors
    for a model; the share of resamples where a statistic is undefined is reported, never silently
    dropped.
- **Meaningful difference:** with n=44, a 95% CI on one accuracy near 0.8 is about ±0.12. I won't
  interpret same- vs cross-family phi differences whose CIs overlap substantially. The threshold
  itself is the user's to pre-register.
- **Stochasticity:** one sample at temperature 0 per (model, case). Temperature 0 isn't
  guaranteed deterministic. Option for PREREG: a second BFCL run to report per-model
  self-agreement.

### 7.5 Gaming resistance
- **Leakage test (tests/test_leakage.py).** The rendered prompt must equal the template filled
  with the two spans and nothing else.
  - The template must not contain label material for any case.
  - The prompt must not contain any identifier: slug, finding id, case id, title, input name,
    input path in every form (relative, full, directory, finding folder), sha256, `shows`, basis,
    grader verdict. This is a hard failure.
  - Identifiers also include space-separated variants of the slug and input name.
  - Text overlaps are found with 8-word shingles from the basis, title, finding narrative, README,
    REPRODUCE, expected.json and evidence files. Each overlap is reduced to its **maximal run**: the
    exact substring of the prompt section covered by overlapping shingles.
  - A run passes only if tests/leakage_allowlist.json lists that **exact substring** for that case,
    source file and section (user decision 2026-11-24; no wildcards).
  - BFCL: 304 exact-run entries (71 distinct texts, all read in full). Every one is the write-up
    quoting the task question, a function schema, the agentic format prompt, or the submission's
    own calls, responses or assistant text.
  - A new leak, or label text glued onto an allowlisted run, changes the run and fails.
  - tests/test_leakage_adversarial.py plants README text and checks that it's caught, both on its
    own and adjacent to an allowlisted run, and that every short basis is caught as an identifier.
  - Bases shorter than 8 words produce no shingles; they are caught by the exact-identifier check.
- **BFCL input key scan:** all 83 key paths were scanned, recursing into JSON inside strings
  (results/bfcl_input_keys.json).
  - The only answer key found is `possible_answers` (4 cases), already dropped.
  - `answer`/`context` are the format the task requires.
  - `card_rewards_start` is a schema parameter.
- **Auditor gaming routes:** always-FAIL (covered by balanced accuracy and the baseline); hedging
  or emitting both verdicts (parser ⇒ invalid); refusing (invalid, reported).

### 7.6 Difficulty
Risk of saturation on BFCL: many constructed FAIL cases are easy, e.g. "I do not know". If a
model makes ≤2 errors, its phi with others is very noisy or undefined. We'll report per-model
error counts first, and we won't interpret correlation on a class with fewer than 5 errors per
model (threshold for PREREG). Impossible cases are the answerability "no" set, reported
separately rather than removed.

## 8. Controls
Per benchmark: positive control = correct-accepted (must PASS), negative = incorrect-rejected
(must FAIL). BFCL: 6 / 5. DeepSWE: 4 / 5 plus the empty patch. Plus the always-FAIL baseline and
the within-class shuffle null for correlations.

## 9. Models
Final set (user decision 2026-11-24, revised the same day after listing each provider's
models; raw lists in results/model_lists/): eight models. Access goes through the user's Adaption
credits (GLM, Qwen, DeepSeek), Meta Muse (Muse Spark) and the Gemini API free tier (Gemini, Gemma).

| family | model ID | provider | role |
|---|---|---|---|
| GLM | glm-5.2 (large), glm-5.3-flash (small) | Adaption | same-family pair 1 (the discovering family) |
| Qwen | qwen3.5-397b (large), qwen3.8-27b (small) | Adaption | same-family pair 2 |
| DeepSeek | deepseek-v4-flash | Adaption | cross-family |
| Google | gemini-3.5-flash (pre-registered fallback applied 2026-11-26, see below) | Gemini API free tier (OpenAI-compatible endpoint) | cross-family; exploratory pair with Gemma |
| Google | gemma-4-31b-it | Gemini API free tier (moved from Adaption: degenerate output in 4/6 calls) | exploratory pair with Gemini; not in the majority vote |
| Meta Muse | muse-spark-1.3 (not the -contributor tier) | Meta Muse | cross-family |

- **Deviation from Tokenless's setup:** glm-5.3 is not offered by Adaption, so glm-5.2 is the large
  GLM model. The GLM pair (glm-5.2 / glm-5.3-flash) therefore does not exactly match Tokenless's
  (glm-5.3 / glm-5.3-flash).
- **Both same-family pairs differ in version as well as size** (GLM 5.2 vs 5.3; Qwen 3.5 vs 3.8),
  so a same-family difference can't be attributed to size alone.
- **Gemini (user decision 2026-11-24):** billing is not available on the Gemini key, so Gemini is the
  strongest Flash-class model on the free tier, not Pro-class. Rule (PREREG.md §3): gemini-3.8-flash; if
  it still returns 503 after retries through 23:59 IST 2026-11-25, gemini-3.5-flash. Chosen on
  availability only, before any results.
- **Gemini rule outcome (recorded 2026-11-26): the fallback applied; gemini-3.5-flash is used for run 1
  and the replicate pass.** This follows the pre-registered rule, so it is not a PREREG deviation.
  Evidence: results/gemini_retries/*.json (one access-check report per attempt) and the loop logs.
  gemini-3.8-flash failed all 18 retry-loop attempts made before the deadline, from 2026-11-24 16:00
  to 2026-11-25 23:01 IST: 17 × HTTP 503 "This model is currently experiencing high demand" and 1 read
  timeout (2026-11-24 16:48). Two earlier probes (scripts/probe_gemini_free.py, 2026-11-24 ~15:35)
  were also 503. Before-deadline attempt times (IST): 11-24 16:00, 16:48, 17:43, 18:28, 19:13, 19:58,
  20:45, 22:15, 23:45; 11-25 01:15, 10:18, 11:49, 13:23, 15:30, 17:00, 20:01, 21:31, 23:01. The gaps
  (11-25 01:15–10:18, 17:00–20:01) are when the machine was asleep, so retries were not evenly
  spaced. After the deadline: 11-26 00:31 was 503; at 11-26 12:20 the ping succeeded but the context
  probe was 503. Neither counts under the rule. The retry loop was stopped on 2026-11-26.
  gemini-3.5-flash passed its access check on 2026-11-26 (largest BFCL prompt fits).
- **Gemini free-tier quota (observed 2026-11-26):** 20 generate requests per day per model
  (quotaId GenerateRequestsPerDayPerProjectPerModel-FreeTier; resets ~08:00 UTC). Run 1 stopped
  cleanly at 16/44 on day 1; scripts/gemini_daily.sh resumes after each reset, finishing run 1 and
  then the replicate pass (~4 more days). The 429 message names "gemini-3.6-flash" although every
  response reports model gemini-3.5-flash; the reason (shared quota bucket or routing) is unknown.
  Gemini's cases are therefore answered across several days, unlike the other models.
- **Run order (user decision 2026-11-24):** once PREREG.md is committed and answerability labels are
  frozen, BFCL runs first for the Adaption and Muse models; Gemini and Gemma join when available.
  Only completion stats are reported until the full set is in.
- **Gemini API free tier:** concurrency 1 and `min_interval_s` set from the AI Studio RPM limit. A
  daily-quota 429 stops that model's run cleanly (`quota_exhausted` logged, nothing else called) and
  the next day's run resumes from the cache.
- **No `-latest` aliases** are used; model version strings are recorded from each response.
- **Pairs:** 28 in total: 2 same-family (primary), 1 exploratory (gemini / gemma), 25 cross-family.
- **Majority-vote set:** glm-5.2, qwen3.5-397b, deepseek-v4-flash, gemini-3.5-flash (fallback),
  muse-spark-1.3.
- **Config:** exact model IDs, endpoints and key env-var names are filled in by the user in
  config/models.json. Keys come only from env vars. Model version strings are recorded from API
  responses. No model is swapped without asking.
- **Temperature:** 0 where supported. If a provider rejects it, the request is re-sent without
  temperature and `temperature_sent=null` plus a note are recorded.

**Reasoning rule (user decision 2026-11-24, one rule for all models).**
- **Reasoning ON wherever the model supports it.** The provider-specific switch is declared per
  model in `reasoning.request_params` and merged into every request.
- **Output cap `max_tokens` = 8192** for every model. Reasoning tokens count against it at most
  providers. A response with `finish_reason=length` is **invalid**, never parsed from partial
  text.
- **Recorded per response:** reasoning token count (from `usage` where the provider reports it,
  otherwise null; where it doesn't but bills thinking in `total_tokens`, as Gemini's endpoint does,
  total − prompt − completion is stored separately as `reasoning_tokens_inferred`). Gemma's inline
  `<thought>…</thought>` block is moved into the reasoning field (`reasoning_source`), reasoning text and its length, the declared mode and the request params.
- **Each model must declare `reasoning.mode`:**
  - `on_via_params`: can toggle, turned on;
  - `always_on`: cannot toggle, always reasons;
  - `always_off`: cannot toggle, no reasoning mode.

  The runner refuses to call a model whose mode is undeclared. `on_via_params` with no params is
  also refused.
- **Models that can't toggle** (`always_on` / `always_off`) are flagged in every record
  (`reasoning_sensitivity_flag`). Every primary and majority-vote result is also computed
  **with and without the flagged models**, as a sensitivity analysis (confirmed by the user,
  2026-11-24). Toggleable models are run once, with reasoning on; there are no reasoning-off runs. A model that silently
  ignores the switch shows up as reasoning tokens = 0 or null under `on_via_params`. That's
  reported per model from the dry run and access check, and you decide whether to reclassify it.
- **Settings are part of the cache key** (`settings_hash`: model id, max_tokens, temperature,
  reasoning). A response made under other settings is never reused.

**Cost (BFCL, per model).** Input is about 107–150k tokens. Output can reach 44 × 8,192 ≈ 360k
tokens in the worst case. A typical 1–3k tokens of reasoning plus answer would be about 45–130k.
The dry run gives real numbers.

**Context policy.**
- Largest prompt: 52,568 chars (DeepSWE fastapi patch), about 15–21k tokens depending on the
  tokenizer. BFCL's largest is 38,029 chars.
- Listed limits (provider /models endpoints, 2026-11-24): glm-5.3-flash and deepseek-v4-flash
  1,048,576; glm-5.2 786,432; qwen3.5-397b 131,072; qwen3.8-27b 262,144; gemma-4-31b-it 256,000
  ; gemini-3.5-flash 1,048,576 input, gemma-4-31b-it 262,144 (Gemini API); muse-spark-1.3 not returned by the endpoint.
- Before the full run, each model's limit is taken from its provider docs or API metadata, and
  every prompt's token count from the provider's counting endpoint or a probe's `usage`.
- If prompt + max_output > limit, the case gets status `over_context` for that model. It is
  **excluded from that model's metrics, listed by case, and never truncated.**
- Pairwise and majority-vote analyses use only the cases every model in the comparison answered,
  and that n is reported with each number.

## 10. Pre-registration
The user writes PREREG.md. **No full run starts until PREREG.md is committed.** The Phase 1 dry
run (5 BFCL cases, one model) may go ahead once keys are set. I won't read PREREG.md to choose
analyses; the analysis computes the §7.4 list.

## 11. Known limitations
- Recognition, not discovery, on a curated, defect-centred set. Strata and benchmarks are
  unevenly covered: DeepSWE has 0 correct-rejected cases, Terminal-Bench is not run, and the
  BFCL memory category is excluded.
- Labels are Tokenless's, and GLM-5.3 discovered the findings (selection effect).
- **GLM pair deviates from Tokenless's:** glm-5.3 is unavailable on our provider, so the large
  GLM model is glm-5.2. Both same-family pairs differ in version as well as size, so same-family
  effects are confounded with version differences.
- **Model coverage:** there are no Anthropic or OpenAI models. In the majority-vote set, three of
  five families (GLM, Qwen, DeepSeek) are open-weight; Gemini and Muse Spark are closed. Gemini is a Flash-class free-tier model (no billing), so the
  closed families aren't represented by their strongest models. Gemma is
  open-weight but only in the exploratory pair. "Cross-family" therefore leans towards open-weight
  families. Results may not carry over to frontier
  closed models from other labs, and open-weight models can share pretraining data and
  distillation lineage, which could raise cross-family correlation.
- **Provider:** five of the eight models are served through one aggregator (Adaption). Serving
  quirks there (quantisation, reasoning switches, temperature handling) affect several families
  at once. Provider and model version strings are recorded per response.
- **Reasoning switches** differ across providers. "Reasoning ON" is not the same amount of
  reasoning everywhere; reasoning token counts are recorded so this can be described, not
  controlled.
- n is small (BFCL 44, clustered in 18 tasks). CIs will be wide and correlation estimates fragile.
- The auditor sees no environment state, tool outputs or execution, so multi-turn and patch cases
  are harder than with a real grader that can run things.
- BFCL functions are shown as JSON in the prompt rather than as API tools.
- Build bug found and fixed (2026-11-24). In build_cases.py, cached function docs were mutated in
  place, so the language hint was repeated across cases. This affected 12 BFCL cases (web_search
  and multi-turn). The official-loader diff caught it. After the fix, 18/18 tasks match, and only
  `task_instructions` changed in cases.jsonl.

## 12. Outside review (required before results are called findings)
- A fresh agent with no build history reviews leakage, the parser, the analysis code and the
  answerability labels.
- The user hand-checks 20 random disagreements (fixed seed) and the answerability sample.
- All assumptions and guesses are listed at hand-off.
