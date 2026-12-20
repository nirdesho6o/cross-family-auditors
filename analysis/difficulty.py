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
# PREREG s11 2026-12-19, rate adjustment: expected co-error under independence (product of the two models'
# error rates on all analysed cases, PREREG s11 2026-12-20), bins [lo, hi), the last closed at 1
EXPECTED_BINS = [(0.0, 0.005), (0.005, 0.01), (0.01, 0.02), (0.02, 0.04), (0.04, 0.08), (0.08, 0.16),
                 (0.16, 0.32), (0.32, 1.0)]
RATE_CONTINUITY = 0.5            # logit covariate: logit((errors + 0.5) / (cases + 1)), PREREG s11 2026-12-20
_X, _W = np.polynomial.hermite.hermgauss(GH_NODES)


def stratum_label(lo, hi):
    return str(lo) if lo == hi else f"{lo}–{hi}"


def stratum_of(d):
    for i, (lo, hi) in enumerate(STRATA):
        if lo <= d <= hi:
            return i
    raise ValueError(f"difficulty {d} outside the pre-registered strata")


def expected_label(i):
    lo, hi = EXPECTED_BINS[i]
    return f"<{hi:g}" if lo == 0 else (f"≥{lo:g}" if i == len(EXPECTED_BINS) - 1 else f"{lo:g}–{hi:g}")


def expected_of(x):
    for i, (lo, hi) in enumerate(EXPECTED_BINS):
        if lo <= x < hi or (i == len(EXPECTED_BINS) - 1 and x == hi):
            return i
    raise ValueError(f"expected co-error {x} outside [0, 1]")


def model_rates(e):
    """A model's FAIL-class error rate computed once on all analysed cases (PREREG s11 2026-12-20; not leave-this-case-
    out, which made a row's bin depend on its own outcome): raw k / n, and on the logit scale with the fixed continuity
    correction logit((k + 0.5) / (n + 1)). Returned per case (the same value on every case)."""
    n, k = len(e), e.sum()
    raw = np.full(n, k / n if n else np.nan)
    p = (k + RATE_CONTINUITY) / (n + 2 * RATE_CONTINUITY)
    return raw, np.full(n, np.log(p / (1 - p)))


def co_error_table(ds, same_pairs, cross_pairs, models, invalid="error"):
    """Per case: the FAIL-class answerable cases every model answered, and for each (pair, case) row its kind,
    co-error and difficulty. Returns (case findings, E matrix models x cases, rows) with rows as arrays
    case index, same (bool), co_error (0/1), difficulty (other models erring), and (rate adjustment) x_hi / x_lo the
    larger / smaller of the two models' logit error rates and expected = the product of their raw error rates, the rates
    computed once on all analysed cases (PREREG s11 2026-12-20)."""
    involved = sorted({x for p in list(same_pairs) + list(cross_pairs) for x in p} | set(models))
    d = ds.subset(ds.answerable & (ds.labels == "fail"))
    d = d.subset(d.answered(involved))
    E = {m: d.errors(m, invalid) for m in involved}
    assert all(not np.isnan(E[m]).any() for m in involved)       # invalid = error; everyone answered
    total = np.sum([E[m] for m in models], axis=0)
    loo = {m: model_rates(E[m]) for m in involved}
    case, same, co, diff, xhi, xlo, expct = [], [], [], [], [], [], []
    for kind, pairs in ((True, same_pairs), (False, cross_pairs)):
        for a, b in pairs:
            ea, eb = E[a], E[b]
            case.append(np.arange(len(ea)))
            same.append(np.full(len(ea), kind))
            co.append(ea * eb)
            diff.append(total - ea - eb)
            xhi.append(np.maximum(loo[a][1], loo[b][1]))
            xlo.append(np.minimum(loo[a][1], loo[b][1]))
            expct.append(loo[a][0] * loo[b][0])
    rows = {"case": np.concatenate(case), "same": np.concatenate(same).astype(bool),
            "co": np.concatenate(co).astype(int), "difficulty": np.concatenate(diff).astype(int),
            "x_hi": np.concatenate(xhi), "x_lo": np.concatenate(xlo), "expected": np.concatenate(expct)}
    return d.findings, d.case_ids, rows


def case_counts(rows, n_cases):
    """Per case: [same rows, same co-errors, cross rows, cross co-errors]."""
    out = np.zeros((n_cases, 4))
    for col, sel in ((0, rows["same"]), (2, ~rows["same"])):
        np.add.at(out[:, col], rows["case"][sel], 1)
        np.add.at(out[:, col + 1], rows["case"][sel], rows["co"][sel])
    return out


class Design:
    """Binomial rows grouped by case for the mixed model: X (rows x p fixed-effect design, first column the
    intercept), n trials and k co-errors per row, case index. Rows are sorted by case; every case needs a row."""

    def __init__(self, X, n, k, case, n_cases):
        o = np.argsort(case, kind="stable")
        self.X = np.asarray(X, float)[o]
        self.n, self.k, self.case = np.asarray(n, float)[o], np.asarray(k, float)[o], np.asarray(case, int)[o]
        self.n_cases = n_cases
        counts = np.bincount(self.case, minlength=n_cases)
        if not (counts > 0).all():
            raise ValueError("every case needs at least one row")
        self.starts = np.concatenate([[0], np.cumsum(counts)[:-1]])
        self.N = np.add.reduceat(self.n, self.starts)[:, None]
        self.K = np.add.reduceat(self.k, self.starts)[:, None]

    def loglik(self, beta, u):
        """Per case, log p(rows | u) up to the binomial coefficients, and its first two derivatives in u.
        u: cases x J (one column per quadrature node)."""
        eta = (self.X @ np.asarray(beta, float))[:, None] + u[self.case]
        p = expit(eta)
        r = lambda a: np.add.reduceat(a, self.starts, axis=0)
        return (r(self.k[:, None] * eta - self.n[:, None] * np.logaddexp(0, eta)),
                r(self.k[:, None] - self.n[:, None] * p), -r(self.n[:, None] * p * (1 - p)))


def counts_design(C):
    """The unadjusted model (a) as a Design: per case one same-family row (X = [1, 1]) and one cross-family row
    (X = [1, 0]) with its counts. C: per-case counts (case_counts)."""
    n = len(C)
    X = np.tile([[1.0, 1.0], [1.0, 0.0]], (n, 1))
    return Design(X, C[:, [0, 2]].ravel(), C[:, [1, 3]].ravel(), np.repeat(np.arange(n), 2), n)


def _mode(D, beta, s2, tol=1e-10, max_iter=400):
    """Per case, the mode of log p(rows | u) - u^2 / (2 s^2). Its u-derivative is strictly decreasing, positive
    below -(trials) s^2 - 1 and negative above (co-errors) s^2 + 1, so the root is bracketed there.
    Safeguarded Newton (rtsafe): a Newton step when it stays inside the bracket and at least halves the previous
    step, bisection otherwise; stops when every case's step is below tol * (1 + |u|)."""
    lo, hi = -D.N * s2 - 1.0, D.K * s2 + 1.0
    m = np.zeros((D.n_cases, 1))
    dx_old = hi - lo
    for _ in range(max_iter):
        _, g, h = D.loglik(beta, m)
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


def _negloglik(theta, D, grad=False):
    """Minus the marginal log-likelihood, theta = (beta..., log s), the case random intercept integrated by adaptive
    Gauss-Hermite quadrature (GH_NODES points centred on each case's conditional mode and scaled by its curvature,
    as lme4's nAGQ). grad=True also returns its gradient: the score of the complete-data likelihood averaged over each
    case's posterior of u, with the same quadrature weights (the derivative of the integral, not of the nodes)."""
    beta, log_s = np.asarray(theta[:-1], float), theta[-1]
    s2 = math.exp(2 * log_s)
    m = _mode(D, beta, s2)
    _, _, h = D.loglik(beta, m)
    sd = 1 / np.sqrt(1 / s2 - h)                           # curvature of the integrand at the mode
    u = m + math.sqrt(2) * sd * _X[None, :]
    ll, _, _ = D.loglik(beta, u)
    lp = ll - u ** 2 / (2 * s2) - 0.5 * math.log(2 * math.pi * s2)        # + log N(u; 0, s^2)
    terms = lp + _X[None, :] ** 2 + np.log(_W)[None, :] + np.log(math.sqrt(2) * sd)
    lse = logsumexp(terms, axis=1)
    f = -float(lse.sum())
    if not grad:
        return f
    w = np.exp(terms - lse[:, None])                       # posterior weights of the nodes, per case
    eta = (D.X @ beta)[:, None] + u[D.case]
    resid = ((D.k[:, None] - D.n[:, None] * expit(eta)) * w[D.case]).sum(axis=1)
    g_beta = D.X.T @ resid
    g_logs = float((w * (u ** 2 / s2 - 1)).sum())
    return f, -np.concatenate([g_beta, [g_logs]])


def _defined(D):
    """Undefined (PREREG s11 2026-12-19): no co-error, or co-errors in every row, in either group (same: X[:, 1] = 1)."""
    same = D.X[:, 1] == 1
    ns, ks, nx, kx = D.n[same].sum(), D.k[same].sum(), D.n[~same].sum(), D.k[~same].sum()
    return 0 < ks < ns and 0 < kx < nx


def _logit_start(D, iters=50):
    """Start values: the fixed effects of the ordinary logistic regression (no case effect), by Newton-Raphson."""
    beta = np.zeros(D.X.shape[1])
    for _ in range(iters):
        p = expit(D.X @ beta)
        H = (D.X * (D.n * p * (1 - p))[:, None]).T @ D.X
        try:
            step = np.linalg.solve(H, D.X.T @ (D.k - D.n * p))
        except np.linalg.LinAlgError:
            return np.zeros(D.X.shape[1])
        beta = np.clip(beta + step, -20, 20)
        if np.max(np.abs(step)) < 1e-10:
            break
    return beta


def _fit(D, method="Nelder-Mead", x0=None):
    """ML fit. Bounds: each fixed effect in [-30, 30], log s in [-10, 3]. Returns (beta, s, loglik), or None if
    undefined or not converged.
    Nelder-Mead (model (a), PREREG s11 2026-12-19 numerical note): derivative-free, so the inner mode-search tolerance
    cannot stall a line search (L-BFGS-B on finite differences did).
    L-BFGS-B (rate-adjusted model, PREREG s11 2026-12-19 rate adjustment): with the analytic gradient of _negloglik
    (about 17x faster than Nelder-Mead at 4 fixed effects). If it does not report success (it can stop in the line
    search on a flat ridge, where the quadrature-weighted score and the quadrature objective differ by ~1e-6
    relative), Nelder-Mead continues from where it stopped and decides convergence."""
    if not _defined(D):
        return None
    p = D.X.shape[1]
    x0 = list(_logit_start(D)) + [0.0] if x0 is None else list(x0)
    bounds = [(-30, 30)] * p + [(-10, 3)]
    nm = lambda x: minimize(_negloglik, x, args=(D,), method="Nelder-Mead", bounds=bounds,
                            options={"xatol": 1e-7, "fatol": 1e-9, "maxiter": 5000, "maxfev": 10000})
    if method == "Nelder-Mead":
        res = nm(x0)
    else:
        res = minimize(_negloglik, x0, args=(D, True), jac=True, method="L-BFGS-B", bounds=bounds,
                       options={"maxiter": 2000, "ftol": 1e-13, "gtol": 1e-7})
        if not res.success:
            res = nm(res.x)
    ok = res.success
    if not ok:
        return None
    return res.x[:-1], math.exp(res.x[-1]), -float(res.fun)


def fit_glmm(C):
    """(a) ML fit of logit P(co_error) = b0 + b1*same + u_case. C: per-case counts (case_counts). Returns b0, b1, s, or
    NaNs if undefined: no co-error or co-errors in every row in either group, or no convergence."""
    ns, ks, nx, kx = np.asarray(C, float).reshape(-1, 4).sum(axis=0)
    r = _fit(counts_design(C)) if 0 < ks < ns and 0 < kx < nx else None
    if r is None:
        return {"b0": math.nan, "b1": math.nan, "s": math.nan, "converged": False}
    (b0, b1), s, ll = r
    return {"b0": float(b0), "b1": float(b1), "s": s, "converged": True, "loglik": ll}


def rate_blocks(rows, n_cases):
    """Per case, the rate-adjusted design's rows (PREREG s11 2026-12-19, rate adjustment): X = [1, same, larger, smaller] of the two
    models' logit error rates (on all analysed cases, PREREG s11 2026-12-20), rows with equal X pooled into one binomial row."""
    X = np.column_stack([np.ones(len(rows["co"])), rows["same"], rows["x_hi"], rows["x_lo"]])
    out = []
    for c in range(n_cases):
        sel = rows["case"] == c
        u, inv = np.unique(X[sel], axis=0, return_inverse=True)
        inv = inv.ravel()
        out.append((u, np.bincount(inv, minlength=len(u)).astype(float),
                    np.bincount(inv, weights=rows["co"][sel], minlength=len(u))))
    return out


def blocks_design(blocks, idx=None):
    """A Design from per-case blocks; idx (a bootstrap resample of case indices) may repeat cases."""
    idx = range(len(blocks)) if idx is None else idx
    sel = [blocks[i] for i in idx]
    return Design(np.vstack([b[0] for b in sel]), np.concatenate([b[1] for b in sel]),
                  np.concatenate([b[2] for b in sel]), np.repeat(np.arange(len(sel)), [len(b[1]) for b in sel]), len(sel))


def fit_glmm_rate_adjusted(D, x0=None):
    """(a) rate-adjusted: logit P(co_error) = b0 + b1*same + b_hi*larger + b_lo*smaller + u_case (PREREG s11
    2026-12-19, rate adjustment). NaNs if undefined (as fit_glmm); D None: no cases."""
    r = _fit(D, "L-BFGS-B", x0) if D is not None else None
    if r is None:
        return {"b0": math.nan, "b1": math.nan, "b_hi": math.nan, "b_lo": math.nan, "s": math.nan, "converged": False}
    (b0, b1, bh, bl), s, ll = r
    return {"b0": float(b0), "b1": float(b1), "b_hi": float(bh), "b_lo": float(bl), "s": s, "converged": True,
            "loglik": ll}


def stratum_index(rows, joint=False):
    """Per row, its difficulty stratum; joint=True (rate adjustment): difficulty stratum x expected co-error bin,
    index = difficulty stratum * len(EXPECTED_BINS) + expected bin."""
    st = np.array([stratum_of(x) for x in rows["difficulty"]], int)
    if joint:
        st = st * len(EXPECTED_BINS) + np.array([expected_of(x) for x in rows["expected"]], int)
    return st


def stratum_counts(rows, n_cases, joint=False):
    """Per case and stratum: [same rows, same co-errors, cross rows, cross co-errors]."""
    st = stratum_index(rows, joint)
    out = np.zeros((n_cases, len(STRATA) * (len(EXPECTED_BINS) if joint else 1), 4))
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


def _strata_table(SC, labels):
    S = SC.sum(axis=0)
    out = []
    for i, lab in enumerate(labels):
        ns, ks, nx, kx = S[i]
        out.append({"stratum": lab, "rows": int(ns + nx), "cases": int(((SC[:, i, 0] + SC[:, i, 2]) > 0).sum()),
                    "same_rows": int(ns), "same_rate": ks / ns if ns else math.nan,
                    "cross_rows": int(nx), "cross_rate": kx / nx if nx else math.nan,
                    "difference": (ks / ns - kx / nx) if ns and nx else math.nan})
    return out


def difficulty_adjusted(ds, same_pairs, cross_pairs, models, th, invalid="error", n_boot=N_BOOT):
    """(a) and (b) of PREREG s11 2026-12-19, unadjusted and rate-adjusted, with findings-level bootstrap CIs.
    The rate covariates and expected co-error are computed once on the analysed cases; a bootstrap resample keeps
    each case's rows with them."""
    findings, case_ids, rows = co_error_table(ds, same_pairs, cross_pairs, models, invalid)
    n = len(case_ids)
    C, SC, SJ = case_counts(rows, n), stratum_counts(rows, n), stratum_counts(rows, n, joint=True)
    blocks = rate_blocks(rows, n)
    fit = fit_glmm(C)
    fit_r = fit_glmm_rate_adjusted(blocks_design(blocks) if n else None)
    orr = lambda b: math.exp(b) if math.isfinite(b) else math.nan
    out = {"n_cases": n, "n_findings": int(len(np.unique(findings))), "n_same_pairs": len(same_pairs),
           "n_cross_pairs": len(cross_pairs), "n_rows": int(len(rows["co"])), "glmm": fit,
           "odds_ratio": orr(fit["b1"]), "glmm_rate_adjusted": fit_r, "odds_ratio_rate_adjusted": orr(fit_r["b1"])}
    out["strata"] = _strata_table(SC, [stratum_label(*s) for s in STRATA])
    out["strata_joint"] = _strata_table(SJ, [(stratum_label(*s), expected_label(j)) for s in STRATA
                                             for j in range(len(EXPECTED_BINS))])
    out["mh_difference"] = mh_risk_difference(SC.sum(axis=0))
    out["mh_difference_rate_adjusted"] = mh_risk_difference(SJ.sum(axis=0))
    if n_boot and n:
        boot = lambda stat: core.ci(core.bootstrap(stat, n, findings, n_boot, th["seed"], "findings"))
        out["ci_b1"] = boot(lambda idx: fit_glmm(C[idx].reshape(-1, 4))["b1"])
        out["ci_mh_difference"] = boot(lambda idx: mh_risk_difference(SC[idx].sum(axis=0)))
        out["ci_b1_rate_adjusted"] = boot(lambda idx: fit_glmm_rate_adjusted(blocks_design(blocks, idx))["b1"])
        out["ci_mh_difference_rate_adjusted"] = boot(lambda idx: mh_risk_difference(SJ[idx].sum(axis=0)))
    return out
