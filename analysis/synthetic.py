"""Synthetic datasets with a planted answer, for testing the analysis code (no real data).

Errors are drawn per case. For a planted pair (a, b) with error rates pa, pb and target phi r,
the joint error distribution is P(both) = pa*pb + r*sqrt(pa(1-pa)pb(1-pb)), so the population phi
between their error indicators is exactly r. All other models' errors are independent. An error
becomes the opposite verdict, or 'invalid' with probability invalid_share.
"""
import math

import numpy as np

from analysis.data import Dataset

MODELS = ["glm-5.2", "glm-5.3-flash", "qwen3.5-397b", "qwen3.8-27b", "deepseek-v4-flash",
          "gemini-3.5-flash", "gemma-4-31b-it", "muse-spark-1.3"]
SAME_PAIRS = [("glm-5.2", "glm-5.3-flash"), ("qwen3.5-397b", "qwen3.8-27b")]
MAJORITY = ["glm-5.2", "qwen3.5-397b", "deepseek-v4-flash", "gemini-3.5-flash", "muse-spark-1.3"]


def joint(pa, pb, r):
    p11 = pa * pb + r * math.sqrt(pa * (1 - pa) * pb * (1 - pb))
    p = np.array([p11, pa - p11, pb - p11, 1 - pa - pb + p11])  # 11, 10, 01, 00
    assert (p >= -1e-12).all(), "phi not attainable for these rates"
    return np.clip(p, 0, None) / np.clip(p, 0, None).sum()


def make(n_findings=60, cases_per_finding=3, fail_share=0.6, rates=None, planted=None,
         invalid_share=0.0, seed=0, answerable_share=1.0, models=MODELS, base=None):
    """rates: {model: {'fail': p, 'pass': p}} error rates (default 0.3 / 0.2).
    planted: {(a, b): {'fail': r, 'pass': r}} target phi per class for chosen pairs.
    base: an earlier synthetic Dataset whose cases (ids, labels, findings, answerability) are reused,
    with fresh errors drawn: a replicate pass of the same cases."""
    rng = np.random.default_rng(seed)
    rates = rates or {}
    planted = planted or {}
    if base is not None:
        n, findings, labels, answerable = len(base.case_ids), base.findings, base.labels, base.answerable
    else:
        n = n_findings * cases_per_finding
        findings = np.repeat([f"f{i:03d}" for i in range(n_findings)], cases_per_finding)
        labels = np.where(rng.random(n) < fail_share, "fail", "pass")
        answerable = rng.random(n) < answerable_share
    err = {m: np.zeros(n, bool) for m in models}
    paired = set()
    for (a, b), rs in planted.items():
        paired |= {a, b}
        for i in range(n):
            cls = labels[i]
            pa = rates.get(a, {}).get(cls, 0.3 if cls == "fail" else 0.2)
            pb = rates.get(b, {}).get(cls, 0.3 if cls == "fail" else 0.2)
            k = rng.choice(4, p=joint(pa, pb, rs.get(cls, 0.0)))
            err[a][i], err[b][i] = k in (0, 1), k in (0, 2)
    for m in models:
        if m in paired:
            continue
        p = np.array([rates.get(m, {}).get(c, 0.3 if c == "fail" else 0.2) for c in labels])
        err[m] = rng.random(n) < p
    verdicts = {}
    for m in models:
        v = np.where(err[m], np.where(labels == "fail", "pass", "fail"), labels).astype(object)
        inv = err[m] & (rng.random(n) < invalid_share)
        v[inv] = "invalid"
        verdicts[m] = v
    # strata as in cases.jsonl: FAIL cases incorrect-accepted / -rejected-control, PASS cases correct-accepted-control
    # / correct-rejected (alternating by case index)
    stratum = np.where(labels == "fail",
                       np.where(np.arange(n) % 4 == 0, "incorrect-rejected-control", "incorrect-accepted"),
                       np.where(np.arange(n) % 2 == 0, "correct-accepted-control", "correct-rejected"))
    return Dataset([f"c{i:04d}" for i in range(n)], labels, findings, answerable,
                   np.array(["synthetic"] * n), verdicts, {"source": "synthetic", "seed": seed}, stratum)


def make_difficulty(families, n_findings=60, cases_per_finding=2, case_sd=1.5, family_sd=0.0, base=-1.5,
                    model_offsets=None, seed=0, benchmark="bfcl"):
    """FAIL-class cases with shared case difficulty (PREREG s11 2026-12-19 tests): model m errs on case c with
    probability expit(base + offset_m + u_c + v_{family(m), c}), u_c ~ N(0, case_sd^2) shared by every model and
    v ~ N(0, family_sd^2) shared within a family only. family_sd = 0: no family effect beyond case difficulty."""
    rng = np.random.default_rng(seed)
    n = n_findings * cases_per_finding
    findings = np.repeat([f"f{i:03d}" for i in range(n_findings)], cases_per_finding)
    u = rng.normal(0, case_sd, n)
    v = {fam: rng.normal(0, family_sd, n) if family_sd else np.zeros(n) for fam in sorted(set(families.values()))}   # sorted: set order varies between processes
    off = model_offsets or {}
    verdicts = {}
    for m, fam in families.items():
        p = 1 / (1 + np.exp(-(base + off.get(m, 0.0) + u + v[fam])))
        verdicts[m] = np.where(rng.random(n) < p, "pass", "fail").astype(object)     # FAIL class: 'pass' = error
    return Dataset([f"d{i:04d}" for i in range(n)], np.array(["fail"] * n), findings, np.ones(n, bool),
                   np.array([benchmark] * n), verdicts, {"source": "synthetic-difficulty", "seed": seed})
