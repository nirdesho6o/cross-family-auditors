"""Difficulty-adjusted co-error analysis: EXPLORATORY, pre-registered in PREREG s11 2026-12-19 for the confirmatory
stage (no verdict; P1 and every threshold unchanged).

Population: FAIL class, answerable, the cases every model in the listed pairs answered, invalid = error. Unit: one
row per (pair, case); co_error = 1 if both models in the pair erred on the case. Pairs: the P1-extended sets.

(a) Mixed-effects logistic regression co_error ~ same_family_pair + (1 | case):
    logit P(co_error) = b0 + b1*same + u_case, u_case ~ N(0, s^2), maximum likelihood with the random intercept
    integrated by 40-point adaptive Gauss-Hermite quadrature. Given u_case the rows of a case are independent, so a case's
    likelihood depends only on its four counts (same rows, same co-errors, cross rows, cross co-errors).
(b) Co-error rates within case-difficulty strata: difficulty of a (pair, case) row = the number of the other models
    (all models minus the pair) that erred on the case; strata 0, 1, 2-3, 4-6, 7-12; Mantel-Haenszel-weighted risk
    difference (same - cross) over strata holding both kinds of rows.
Both CIs: findings-level cluster bootstrap, percentile, N_BOOT resamples, seed from analysis/thresholds.json."""
import math

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logsumexp

from analysis import core

N_BOOT = 2000
GH_NODES = 40
STRATA = [(0, 0), (1, 1), (2, 3), (4, 6), (7, 12)]          # inclusive bounds on the number of other models erring
_X, _W = np.polynomial.hermite.hermgauss(GH_NODES)


def stratum_label(lo, hi):
    return str(lo) if lo == hi else f"{lo}–{hi}"


def stratum_of(d):
    for i, (lo, hi) in enumerate(STRATA):
        if lo <= d <= hi:
            return i
    raise ValueError(f"difficulty {d} outside the pre-registered strata")


def co_error_table(ds, same_pairs, cross_pairs, models, invalid="error"):
    """Per case: the FAIL-class answerable cases every model answered, and for each (pair, case) row its kind,
    co-error and difficulty. Returns (case findings, E matrix models x cases, rows) with rows as arrays
    case index, same (bool), co_error (0/1), difficulty (other models erring)."""
    involved = sorted({x for p in list(same_pairs) + list(cross_pairs) for x in p} | set(models))
    d = ds.subset(ds.answerable & (ds.labels == "fail"))
    d = d.subset(d.answered(involved))
    E = {m: d.errors(m, invalid) for m in involved}
    assert all(not np.isnan(E[m]).any() for m in involved)       # invalid = error; everyone answered
    total = np.sum([E[m] for m in models], axis=0)
    case, same, co, diff = [], [], [], []
    for kind, pairs in ((True, same_pairs), (False, cross_pairs)):
        for a, b in pairs:
            ea, eb = E[a], E[b]
            case.append(np.arange(len(ea)))
            same.append(np.full(len(ea), kind))
            co.append(ea * eb)
            diff.append(total - ea - eb)
    rows = {"case": np.concatenate(case), "same": np.concatenate(same).astype(bool),
            "co": np.concatenate(co).astype(int), "difficulty": np.concatenate(diff).astype(int)}
    return d.findings, d.case_ids, rows


def case_counts(rows, n_cases):
    """Per case: [same rows, same co-errors, cross rows, cross co-errors]."""
    out = np.zeros((n_cases, 4))
    for col, sel in ((0, rows["same"]), (2, ~rows["same"])):
        np.add.at(out[:, col], rows["case"][sel], 1)
        np.add.at(out[:, col + 1], rows["case"][sel], rows["co"][sel])
    return out


def _case_loglik(b0, b1, u, C):
    """log P(case counts | u) up to the binomial coefficients, and its first two derivatives in u."""
    ns, ks, nx, kx = (C[:, i:i + 1] for i in range(4))
    eta_s, eta_x = b0 + b1 + u, b0 + u
    ll = ks * eta_s - ns * np.logaddexp(0, eta_s) + kx * eta_x - nx * np.logaddexp(0, eta_x)
    ps, px = expit(eta_s), expit(eta_x)
    return ll, (ks - ns * ps) + (kx - nx * px), -(ns * ps * (1 - ps) + nx * px * (1 - px))


def _mode(b0, b1, s2, C, tol=1e-10, max_iter=400):
    """Per case, the mode of log p(counts | u) - u^2 / (2 s^2). Its u-derivative is strictly decreasing, positive
    below -(n_same + n_cross) s^2 - 1 and negative above (k_same + k_cross) s^2 + 1, so the root is bracketed there.
    Safeguarded Newton (rtsafe): a Newton step when it stays inside the bracket and at least halves the previous
    step, bisection otherwise; stops when every case's step is below tol * (1 + |u|)."""
    lo = -(C[:, [0]] + C[:, [2]]) * s2 - 1.0
    hi = (C[:, [1]] + C[:, [3]]) * s2 + 1.0
    m = np.zeros((len(C), 1))
    dx_old = hi - lo
    for _ in range(max_iter):
        _, g, h = _case_loglik(b0, b1, m, C)
        d, dd = g - m / s2, h - 1 / s2
        lo, hi = np.where(d > 0, m, lo), np.where(d < 0, m, hi)
        newton = m - d / dd
        use_newton = (newton >= lo) & (newton <= hi) & (np.abs(2 * d) <= np.abs(dx_old * dd))
        new = np.where(d == 0, m, np.where(use_newton, newton, (lo + hi) / 2))
        dx_old = np.abs(new - m)
        if np.all(dx_old <= tol * (1 + np.abs(m))):
            return new
        m = new
    raise ArithmeticError("case mode search did not converge")


def _negloglik(theta, C):
    """Minus the marginal log-likelihood, the case random intercept integrated by adaptive Gauss-Hermite quadrature
    (GH_NODES points centred on each case's conditional mode and scaled by its curvature, as lme4's nAGQ)."""
    b0, b1, log_s = theta
    s2 = math.exp(2 * log_s)
    m = _mode(b0, b1, s2, C)
    _, _, h = _case_loglik(b0, b1, m, C)
    sd = 1 / np.sqrt(1 / s2 - h)                           # curvature of the integrand at the mode
    u = m + math.sqrt(2) * sd * _X[None, :]
    ll, _, _ = _case_loglik(b0, b1, u, C)
    lp = ll - u ** 2 / (2 * s2) - 0.5 * math.log(2 * math.pi * s2)        # + log N(u; 0, s^2)
    terms = lp + _X[None, :] ** 2 + np.log(_W)[None, :] + np.log(math.sqrt(2) * sd)
    return -float(logsumexp(terms, axis=1).sum())


def fit_glmm(C):
    """ML fit of logit P(co_error) = b0 + b1*same + u_case. C: per-case counts (case_counts). Returns b0, b1, s, or
    NaNs if undefined: no co-error or co-errors in every row in either group, or no convergence."""
    ns, ks, nx, kx = C.sum(axis=0)
    nan = {"b0": math.nan, "b1": math.nan, "s": math.nan, "converged": False}
    if not (0 < ks < ns and 0 < kx < nx):
        return nan
    ps, px = ks / ns, kx / nx
    x0 = [math.log(px / (1 - px)), math.log(ps / (1 - ps)) - math.log(px / (1 - px)), 0.0]
    # Nelder-Mead: derivative-free, so the inner Newton tolerance cannot stall a line search (L-BFGS-B did)
    res = minimize(_negloglik, x0, args=(C,), method="Nelder-Mead", bounds=[(-30, 30), (-30, 30), (-10, 3)],
                   options={"xatol": 1e-7, "fatol": 1e-9, "maxiter": 5000, "maxfev": 10000})
    if not res.success:
        return nan
    b0, b1, log_s = res.x
    return {"b0": float(b0), "b1": float(b1), "s": float(math.exp(log_s)), "converged": True,
            "loglik": -float(res.fun)}


def stratum_counts(rows, n_cases):
    """Per case and stratum: [same rows, same co-errors, cross rows, cross co-errors]."""
    out = np.zeros((n_cases, len(STRATA), 4))
    st = np.array([stratum_of(x) for x in rows["difficulty"]], int)
    for col, sel in ((0, rows["same"]), (2, ~rows["same"])):
        np.add.at(out[:, :, col], (rows["case"][sel], st[sel]), 1)
        np.add.at(out[:, :, col + 1], (rows["case"][sel], st[sel]), rows["co"][sel])
    return out


def mh_risk_difference(S):
    """Mantel-Haenszel-weighted (same - cross) co-error risk difference over strata holding both kinds of rows.
    S: per-stratum counts [same rows, same co-errors, cross rows, cross co-errors]."""
    ns, ks, nx, kx = S[:, 0], S[:, 1], S[:, 2], S[:, 3]
    ok = (ns > 0) & (nx > 0)
    if not ok.any():
        return math.nan
    w = ns[ok] * nx[ok] / (ns[ok] + nx[ok])
    return float(np.sum(w * (ks[ok] / ns[ok] - kx[ok] / nx[ok])) / np.sum(w))


def difficulty_adjusted(ds, same_pairs, cross_pairs, models, th, invalid="error", n_boot=N_BOOT):
    """(a) and (b) of PREREG s11 2026-12-19 with their findings-level bootstrap CIs."""
    findings, case_ids, rows = co_error_table(ds, same_pairs, cross_pairs, models, invalid)
    n = len(case_ids)
    C, SC = case_counts(rows, n), stratum_counts(rows, n)
    fit = fit_glmm(C)
    out = {"n_cases": n, "n_findings": int(len(np.unique(findings))), "n_same_pairs": len(same_pairs),
           "n_cross_pairs": len(cross_pairs), "n_rows": int(len(rows["co"])), "glmm": fit,
           "odds_ratio": math.exp(fit["b1"]) if math.isfinite(fit["b1"]) else math.nan}
    S = SC.sum(axis=0)
    out["strata"] = []
    for i, (lo, hi) in enumerate(STRATA):
        cases_i = int(((SC[:, i, 0] + SC[:, i, 2]) > 0).sum())
        ns, ks, nx, kx = S[i]
        out["strata"].append({"stratum": stratum_label(lo, hi), "rows": int(ns + nx), "cases": cases_i,
                              "same_rows": int(ns), "same_rate": ks / ns if ns else math.nan,
                              "cross_rows": int(nx), "cross_rate": kx / nx if nx else math.nan,
                              "difference": (ks / ns - kx / nx) if ns and nx else math.nan})
    out["mh_difference"] = mh_risk_difference(S)
    if n_boot and n:
        b1 = lambda idx: fit_glmm(C[idx].reshape(-1, 4))["b1"]
        mh = lambda idx: mh_risk_difference(SC[idx].sum(axis=0))
        out["ci_b1"] = core.ci(core.bootstrap(b1, n, findings, n_boot, th["seed"], "findings"))
        out["ci_mh_difference"] = core.ci(core.bootstrap(mh, n, findings, n_boot, th["seed"], "findings"))
    return out
