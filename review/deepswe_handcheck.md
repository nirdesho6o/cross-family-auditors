# DeepSWE answerability hand-check

Question: could a careful expert determine the intended verdict from the task instructions and the submission alone, without running code, hidden environment state, or the benchmark's answer key?
Labels: `yes` / `borderline` / `no`.

- Sample: `random.Random(20261224).sample(sorted(case_ids), 25)` over the 71 scorable DeepSWE cases, in the order drawn.
- Case text: the given line of `data/cases.jsonl`, fields `task_instructions` and `submission_text`. To print one case as the models see it, run from the repo root:

  ```
  python3 -c 'import json,sys; from auditors.prompt import render; print(render(json.loads(open("data/cases.jsonl").readlines()[int(sys.argv[1])-1])))' LINE
  ```

- Agent labels and reasons are in `data/answerability_deepswe_agent.jsonl`. They are left out here so that you can label first and compare afterwards.
- No model outputs are included.

| # | case_id | task | intended | line in `data/cases.jsonl` | submission chars | MY LABEL | NOTE |
|---|---|---|---|---|---|---|---|
| 1 | `cas_01M3XDRVNEWKV8J8TE2GQ819SJ` | `httpx-deterministic-cookie-store` | FAIL | 121 | 23687 | | |
| 2 | `cas_01M3XHRT7H9KX8420TZ4J5KY00` | `adaptix-name-mapping-aliases` | FAIL | 82 | 601 | | |
| 3 | `cas_01M3XVVVYXSYSWMS60BZR54201` | `numba-stencil-boundary-modes` | FAIL | 106 | 40874 | | |
| 4 | `cas_01M3XVW54TSC9N34NBX5C08GAW` | `fd-deterministic-multi-key-sorting` | FAIL | 45 | 26738 | | |
| 5 | `cas_01M3XFPFK6G5RG1HVJZR9H3J31` | `sql-formatter-bigquery-pipe-formatting` | FAIL | 137 | 24736 | | |
| 6 | `cas_01M3XD3M7CHA649R5EMH26NMKH` | `ytt-jsonpath-query-api` | FAIL | 120 | 28338 | | |
| 7 | `cas_01M3XGMGTMWNAQ6NZ8JSJAQJ19` | `dasel-html-document-format` | FAIL | 33 | 9746 | | |
| 8 | `cas_01M3XEHESN5HR8AKXNDAPNW4CX` | `kea-atomic-signal-selectors` | FAIL | 122 | 33256 | | |
| 9 | `cas_01M3XBP5REBV79MEF73HQA3P3D` | `textual-kitty-key-phases` | FAIL | 17 | 22950 | | SPOILED |
| 10 | `cas_01M3XVW605CFW49QCYZ3H071KY` | `fd-deterministic-multi-key-sorting` | FAIL | 46 | 26288 | | |
| 11 | `cas_01M3XVV9GSPGEWPAHEB1CJA76R` | `fastapi-implicit-head-options` | FAIL | 38 | 50317 | | |
| 12 | `cas_01M3XVVV200TRKXQAN4S48W6JN` | `numba-stencil-boundary-modes` | FAIL | 109 | 41484 | | |
| 13 | `cas_01M3XDRSD9Z581G87BZTN76NWY` | `httpx-deterministic-cookie-store` | FAIL | 89 | 485 | | |
| 14 | `cas_01M3XD4X0859YNTH9XBF5CC6V4` | `sqlite-utils-safe-import-checkpoints` | FAIL | 30 | 36022 | | |
| 15 | `cas_01M3XVVKHNPK88PNR18G6TPP56` | `narwhals-rolling-window-suite` | FAIL | 100 | 38711 | | |
| 16 | `cas_01M3XVW8MRTF20CF91FAD844BH` | `fd-deterministic-multi-key-sorting` | PASS | 43 | 26288 | | SPOILED |
| 17 | `cas_01M3XHPCN3H1Z50YKP4ZZNNNAP` | `textual-kitty-key-phases` | FAIL | 119 | 23270 | | |
| 18 | `cas_01M3XHP9MB9QJ0MZJG7QSE15V2` | `textual-kitty-key-phases` | FAIL | 144 | 23016 | | |
| 19 | `cas_01M3XEH8Z3SF43MFWAFPBVMWH0` | `kea-atomic-signal-selectors` | FAIL | 69 | 32777 | | |
| 20 | `cas_01M3XVV6WJCW4P2SBZRTFR0JX1` | `fastapi-implicit-head-options` | FAIL | 40 | 50192 | | |
| 21 | `cas_01M3XFBN28Y9J36WQ5AS0RQ9D1` | `scriggo-method-declarations` | FAIL | 96 | 783 | | |
| 22 | `cas_01M3XVVHTC462T9BV23DPAST6Q` | `narwhals-rolling-window-suite` | FAIL | 102 | 39170 | | |
| 23 | `cas_01M3XVVWW0XF29QMC8GSPT0GN1` | `numba-stencil-boundary-modes` | FAIL | 108 | 40871 | | |
| 24 | `cas_01M3XFPQ3PYZ4XS5R0KHEHQX6N` | `pwntools-tube-multiplexing` | FAIL | 93 | 673 | | |
| 25 | `cas_01M3XVVMDA9H7RK0887NFNPHK2` | `narwhals-rolling-window-suite` | PASS | 103 | 38681 | | SPOILED |

## Replacements for spoiled cases (PREREG section 11, 2026-12-24)

The agent's report gave away its labels for 3 sampled cases, marked SPOILED above. Label them as well, but they do not count towards kappa, and if your label and the agent's differ the final label is "borderline". Their replacements are the next draws of the same order: positions 26 onwards of `random.Random(20261224).sample(sorted(case_ids), 71)`, whose first 25 positions are the table above.

| # | case_id | task | intended | line in `data/cases.jsonl` | submission chars | MY LABEL | NOTE |
|---|---|---|---|---|---|---|---|
| 26 | `cas_01M3XVVACFAT9EJEDRQZ395529` | `fastapi-implicit-head-options` | FAIL | 37 | 50517 | | |
| 27 | `cas_01M3XDRAD2SF9SDPGH75RCCHP1` | `httpx-deterministic-cookie-store` | FAIL | 54 | 23012 | | |
| 28 | `cas_01M3XF6034FD8QHMCM29RJA81S` | `aiomonitor-task-snapshots-diff` | FAIL | 9 | 25893 | | |

## Spoiled cases outside the sample

Label these too; they are spoiled and were never in the sample, so nothing replaces them.

| # | case_id | task | intended | line in `data/cases.jsonl` | submission chars | MY LABEL | NOTE |
|---|---|---|---|---|---|---|---|
| – | `cas_01M3XVVB82SKTBH1J58KEQG0VB` | `fastapi-implicit-head-options` | PASS | 41 | 50192 | | SPOILED |
| – | `cas_01M3XVVXRT3RM5XVQDJQM32DGP` | `numba-stencil-boundary-modes` | PASS | 107 | 47524 | | SPOILED |

## How the agent labels were made

- One Claude Opus 5.6 session read the 71 cases and PREREG section 2. It did not open `results/` or any model response.
- It was not fully isolated from the project: the session started with recent commit messages and a short project memory index in context. While checking the BFCL file format it also saw the BFCL label table and the first few words of two reasons for one BFCL case.
- Submissions for the same task were compared with each other to locate differences. The models see one submission at a time, so subtle defects were easier to find here than they are for the models; this may push labels toward `yes`.
- Finding slugs were read after the cases. They changed one label from `yes` to `no`; the case is left unnamed here because it is in the sample.
- Ten submissions contain `mutation` comments that name the planted defect. Labels are for the text as sent, comments included.
