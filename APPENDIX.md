# Appendix

## Cost

### nemotron-3-ultra on Hugging Face (Fireworks route)

Actual spend is the figure on the Hugging Face dashboard, read by the author on 2026-12-25. Logged spend is the billed cost stored in our own records.

| | Requests | USD |
|---|---|---|
| **Actual (HF dashboard)** | **about 710** | **8.55** |
| Logged: accepted DeepSWE responses (61 cases × 2 replicates) | 122 | 0.62 |
| Logged: accepted BFCL responses (44 cases × 2 replicates) | 88 | 0.14 |
| Logged: dry run, access probes and pings | 9 | 0.04 |
| Logged: rejected DeepSWE calls billed at the wrong rate (last error of each case only) | 61 | 1.17 |
| **Logged, total** | **280** | **1.97** |
| **Not logged (actual minus logged)** | **about 430** | **about 6.58** |

- **What the unlogged part is:** until 2026-12-25 the runner stored only the last error of a case, so the cost of its earlier failed attempts was lost. Attempt counts in the records give 420 such attempts: 396 on DeepSWE and 24 on BFCL. The few remaining requests are probably test calls made on 2026-12-15 that were not saved.
- **Size check:** USD 6.58 over about 430 requests is about USD 0.015 each, near the USD 0.019 average of the 61 logged rejections. This fits rejected calls being charged, but the individual bills cannot be recovered.
- **What it bought:** about USD 0.76 of the 8.55 paid for responses used in the study. Most of the rest was retries of calls the provider check rejected.
- **Fixed since:** every attempt is logged with its billed cost, and a provider mismatch is not retried (PREREG section 11, 2026-12-25).
