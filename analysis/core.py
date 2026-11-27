"""Statistics used by the pre-registered analysis (PREREG.md sections 5, 7, 8).

Error indicators are float arrays: 1.0 = error, 0.0 = correct, nan = not available for that
analysis (missing response, over_context, or invalid under the exclude-invalid analysis).
Nothing here reads files; analysis/data.py builds the arrays.
"""
import math

import numpy as np


# ---------------------------------------------------------------- pair statistics

def _paired(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    m = ~(np.isnan(x) | np.isnan(y))
    return x[m], y[m]


def phi(x, y):
    """Phi coefficient between two binary error vectors (cases where both are defined).
    nan when either vector is constant (phi undefined) or fewer than 2 cases."""
    x, y = _paired(x, y)
    n = len(x)
    if n < 2:
        return math.nan
    sx, sy, sxy = x.sum(), y.sum(), (x * y).sum()
    den = sx * (n - sx) * sy * (n - sy)
    if den <= 0:
        return math.nan
    return float((n * sxy - sx * sy) / math.sqrt(den))


def kappa(x, y):
    """Cohen's kappa between two binary error vectors; nan when chance agreement is 1."""
    x, y = _paired(x, y)
    n = len(x)
    if n == 0:
        return math.nan
    po = float((x == y).mean())
    px, py = x.mean(), y.mean()
    pe = float(px * py + (1 - px) * (1 - py))
    if pe >= 1:
        return math.nan
    return (po - pe) / (1 - pe)


def n_errors(x):
    x = np.asarray(x, float)
    return int(np.nansum(x))


# ---------------------------------------------------------------- bootstrap

def cluster_indices(clusters, rng):
    """One findings-level bootstrap resample: draw findings with replacement and keep all their
    cases. Returns case indices (a finding drawn twice contributes its cases twice)."""
    clusters = np.asarray(clusters)
    uniq = np.unique(clusters)
    if len(uniq) == 0:                      # empty population: every statistic is undefined
        return np.array([], int)
    members = {c: np.flatnonzero(clusters == c) for c in uniq}
    draw = rng.choice(uniq, size=len(uniq), replace=True)
    return np.concatenate([members[c] for c in draw])


def case_indices(n, rng):
    return rng.integers(0, n, size=n)


def bootstrap(stat, n_cases, clusters, n_boot, seed, level="findings"):
    """Bootstrap a statistic stat(idx) -> float or dict of floats.
    level 'findings' (primary) or 'cases' (secondary). Returns a list of resampled values."""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n_boot):
        idx = cluster_indices(clusters, rng) if level == "findings" else case_indices(n_cases, rng)
        out.append(stat(idx))
    return out


def ci(values, alpha=0.05):
    """Percentile CI over the defined (finite) resamples, plus the share that were undefined."""
    v = np.asarray([x for x in values if x is not None], float)
    fin = v[np.isfinite(v)]
    und = 1 - len(fin) / len(v) if len(v) else 1.0
    if len(fin) == 0:
        return {"lo": math.nan, "hi": math.nan, "share_undefined": und, "n_defined": 0}
    lo, hi = np.percentile(fin, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return {"lo": float(lo), "hi": float(hi), "share_undefined": float(und), "n_defined": int(len(fin))}


def jackknife(stat, n_cases, clusters, level="findings"):
    """Leave-one-out values of stat: one finding at a time (findings level) or one case (cases level)."""
    clusters = np.asarray(clusters)
    if level == "findings":
        return [stat(np.flatnonzero(clusters != c)) for c in np.unique(clusters)]
    return [stat(np.delete(np.arange(n_cases), i)) for i in range(n_cases)]


def ci_bca(values, theta_hat, jack, alpha=0.05):
    """Bias-corrected and accelerated percentile CI (Efron 1987) over the defined resamples.
    Bias correction from the share of resamples below the full-data estimate; acceleration from the
    (leave-one-finding-out) jackknife. nan bounds if either cannot be estimated."""
    from scipy.stats import norm
    v = np.asarray([x for x in values if x is not None], float)
    fin = v[np.isfinite(v)]
    und = 1 - len(fin) / len(v) if len(v) else 1.0
    out = {"lo": math.nan, "hi": math.nan, "share_undefined": float(und), "n_defined": int(len(fin)), "method": "bca"}
    if len(fin) == 0 or not math.isfinite(theta_hat):
        return out
    prop = (np.sum(fin < theta_hat) + 0.5 * np.sum(fin == theta_hat)) / len(fin)
    if prop <= 0 or prop >= 1:
        return out
    z0 = norm.ppf(prop)
    j = np.asarray([x for x in jack if x is not None and math.isfinite(x)], float)
    if len(j) < 3:
        return out
    d = j.mean() - j
    den = 6 * (np.sum(d ** 2)) ** 1.5
    a = float(np.sum(d ** 3) / den) if den > 0 else 0.0
    qs = []
    for z in (norm.ppf(alpha / 2), norm.ppf(1 - alpha / 2)):
        qs.append(100 * norm.cdf(z0 + (z0 + z) / (1 - a * (z0 + z))))
    lo, hi = np.percentile(fin, qs)
    out.update(lo=float(lo), hi=float(hi), z0=float(z0), acceleration=a)
    return out


def boot_ci(stat, n_cases, clusters, n_boot, seed, level="findings", method="percentile", jack_stat=None):
    """Bootstrap CI by the chosen method ('percentile' as pre-registered, or 'bca'). jack_stat: the
    statistic used for the jackknife and the full-data estimate (defaults to stat)."""
    vals = bootstrap(stat, n_cases, clusters, n_boot, seed, level)
    if method == "percentile":
        return {**ci(vals), "method": "percentile"}
    if method == "bca":
        js = jack_stat or stat
        return ci_bca(vals, js(np.arange(n_cases)), jackknife(js, n_cases, clusters, level))
    raise ValueError(method)


# ---------------------------------------------------------------- permutation null (section 8)

def shuffled_null(x, y, n_perm, seed):
    """Within-class shuffled baseline: permute y's errors among the cases (x, y already restricted
    to one class), keeping both error rates and breaking case alignment. Returns mean and 2.5-97.5%
    band of phi under the null, and the share of permutations where phi was undefined."""
    x, y = _paired(x, y)
    rng = np.random.default_rng(seed)
    vals = [phi(x, rng.permutation(y)) for _ in range(n_perm)]
    c = ci(vals)
    fin = np.asarray([v for v in vals if np.isfinite(v)])
    return {"mean": float(fin.mean()) if len(fin) else math.nan, "lo": c["lo"], "hi": c["hi"],
            "share_undefined": c["share_undefined"]}


# ---------------------------------------------------------------- accuracy / majority vote (P2)

def balanced_accuracy(correct, labels):
    """Mean of per-class accuracy over the classes present. correct: 1/0/nan; labels: 'pass'/'fail'."""
    correct = np.asarray(correct, float); labels = np.asarray(labels)
    accs = []
    for cls in ("fail", "pass"):
        m = (labels == cls) & ~np.isnan(correct)
        if m.any():
            accs.append(correct[m].mean())
    return float(np.mean(accs)) if len(accs) == 2 else math.nan


def poisson_binomial(ps):
    """Distribution of the number of successes for independent Bernoulli(ps): array of length len(ps)+1."""
    dist = np.zeros(len(ps) + 1); dist[0] = 1.0
    for p in ps:
        dist[1:] = dist[1:] * (1 - p) + dist[:-1] * p
        dist[0] *= (1 - p)
    return dist


def poisson_binomial_at_least(ps, k):
    """P(at least k successes) for independent Bernoulli(ps)."""
    return float(poisson_binomial(ps)[k:].sum())


def independent_majority_ba(correct_matrix, labels):
    """Balanced accuracy the majority vote would get if the models' errors were independent (P2 quantity c),
    using the same voting rule as the observed vote: in each case, a majority of the models with a valid
    answer there (nan = no valid answer), ties dropped. Each model's accuracy is its per-class accuracy
    over its valid answers. Per case, P(majority correct | not a tie); averaged over the class's cases
    with at least one valid voter; balanced over the two classes."""
    C = np.asarray(correct_matrix, float)
    labels = np.asarray(labels)
    accs = []
    for cls in ("fail", "pass"):
        m = labels == cls
        if not m.any():
            return math.nan
        acc = np.array([np.nanmean(row[m]) if np.isfinite(row[m]).any() else np.nan for row in C])
        per_case = []
        for j in np.flatnonzero(m):
            voters = np.isfinite(C[:, j]) & np.isfinite(acc)
            n = int(voters.sum())
            if n == 0:
                continue
            dist = poisson_binomial(acc[voters])
            win = dist[n // 2 + 1:].sum()
            tie = dist[n // 2] if n % 2 == 0 else 0.0
            if tie < 1:
                per_case.append(win / (1 - tie))
        if not per_case:
            return math.nan
        accs.append(float(np.mean(per_case)))
    return float(np.mean(accs))
