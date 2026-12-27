"""Pre-registered analyses (PREREG.md sections 5, 7, 8), computed on a Dataset.

Populations are chosen by the caller (answerable vs all cases; benchmarks). Within a population:
  - FAIL class = cases with intended verdict FAIL; PASS class likewise.
  - Errors: invalid = error (primary) or invalid excluded (secondary), see Dataset.errors.
  - CIs: findings-level bootstrap (primary) and case-level bootstrap (secondary), percentile 95%.
Every result carries n cases, n findings and error counts.

Interpretation choices the PREREG text leaves open are named in INTERPRETATIONS and reported with
the results (they are not decided silently).
"""
import itertools
import math
import statistics

import numpy as np

from analysis import core

INTERPRETATIONS = {  # rules fixed in PREREG.md section 11 (2026-11-26) unless marked "builder's reading"
    "p1_cross_pairs": "cross-family pairs = the 10 pairs among the majority-vote set",
    "p1_cross_mean": "cross-family mean excludes pairs failing the saturation rule (listed); the inclusive mean is also "
                     "reported. Which pairs pass is decided on the full data and held fixed in the bootstrap (builder's reading)",
    "p1_median_test": "median comparisons use point estimates; the median is over the cross pairs in the (exclusive) mean "
                      "(builder's reading)",
    "p1_categories": "saturation fails for a same-family pair -> inconclusive; point estimate <= 0 or < 0.05 -> refuted; "
                     "CI excludes 0 and both same pairs > median -> supported; CI excludes 0 and exactly one -> partially "
                     "supported; CI includes 0 (estimate >= 0.05) -> inconclusive; CI excludes 0 and neither -> not supported",
    "pilot": "BFCL alone is a descriptive pilot: no verdicts are issued",
    "p2_invalid_vote": "primary: an invalid answer is a vote for the wrong verdict; cases where a majority-set model has "
                       "no response are dropped. Exclude-invalid secondary: majority over the valid votes; ties are "
                       "dropped and counted (approved by the author 2026-11-26)",
    "p2_independence": "the independence prediction (c) uses the same voting rule as the observed vote: per case, a "
                       "majority of that case's valid voters, ties dropped, given each model's per-class accuracy on "
                       "its valid answers (author decision, review #13)",
    "p2_decision": "supported if a-b <= 0.5*(c-b) and the observed-gain CI upper bound < c-b; refuted if that upper "
                   "bound >= c-b; otherwise inconclusive (c-b is the point estimate)",
    "p2_pass_side": "P2's PASS side uses BFCL PASS cases only (DESIGN 7.4 excludes DeepSWE PASS); the version including "
                    "DeepSWE PASS cases is reported as exploratory (builder's reading, PREREG section 11, 2026-11-27)",
    "p3_recall": "FAIL-class recall = 1 - FAIL-class error rate (invalid = error in the primary analysis)",
    "common_cases": "each comparison (a P1 result, P3, P2) uses only the cases every model in it answered (DESIGN "
                    "section 9); an invalid answer counts as answered. Within that set, the exclude-invalid analysis "
                    "drops invalid answers pair by pair. n is reported per comparison. In P1-extended the set is taken "
                    "over the 13 models other than nemotron-3-ultra; each pair with nemotron-3-ultra then uses the cases "
                    "it answered (PREREG section 11, 2026-12-25)",
    "cross_undefined_in_resample": "in a bootstrap resample, a cross-family pair whose phi is undefined is left out "
                                   "of that resample's cross mean; for each result the share of resamples in which "
                                   "each cross pair was undefined is reported (findings-level bootstrap)",
    "undefined_phi": "phi is undefined when a model's errors are constant on the cases; such resamples are "
                     "dropped from the CI and their share is reported",
}


# PREREG s11 2026-12-25: 10 DeepSWE cases are missing for this model; pairs with it use the cases both models answered
PAIRWISE_MODEL = "nemotron-3-ultra"


def _cls(ds, cls):
    return ds.subset(ds.labels == cls)


def pair_result(ds, a, b, cls, th, invalid="error", null=True):
    """Phi, kappa, CIs, shuffled baseline and saturation for one pair within one class."""
    d = _cls(ds, cls)
    ea, eb = d.errors(a, invalid), d.errors(b, invalid)
    both = ~(np.isnan(ea) | np.isnan(eb))
    nb = th["n_boot"] or 0
    out = {"pair": [a, b], "class": cls, "invalid": invalid,
           "n_cases": int(both.sum()), "n_findings": int(len(np.unique(d.findings[both]))),
           "errors_a": int(np.nansum(ea[both])), "errors_b": int(np.nansum(eb[both])),
           "phi": core.phi(ea, eb), "kappa": core.kappa(ea, eb)}
    smin = th["saturation_min_errors"]
    out["saturation_ok"] = None if smin is None else (out["errors_a"] >= smin and out["errors_b"] >= smin)
    if nb:
        stat = lambda idx: core.phi(ea[idx], eb[idx])
        out["ci_findings"] = core.boot_ci(stat, len(ea), d.findings, nb, th["seed"], "findings", th.get("ci_method", "percentile"))
        out["ci_cases"] = core.boot_ci(stat, len(ea), d.findings, nb, th["seed"], "cases", th.get("ci_method", "percentile"))
        if null:
            out["shuffled_null"] = core.shuffled_null(ea, eb, nb, th["seed"])
    return out


def p1(ds, same_pairs, majority, th, invalid="error", cls="fail", pilot=False):
    """P1: mean phi of the same-family pairs minus mean phi of the cross-family pairs (FAIL class)."""
    cross = list(itertools.combinations(majority, 2))
    involved = sorted(set(majority) | {x for p in same_pairs for x in p})
    n_before = int((ds.labels == cls).sum())
    ds = ds.subset(ds.answered(involved))          # common cases for this comparison
    d = _cls(ds, cls)
    E = {m: d.errors(m, invalid) for m in involved}

    same = [pair_result(ds, a, b, cls, th, invalid, null=True) for a, b in same_pairs]
    crossr = [pair_result(ds, a, b, cls, th, invalid, null=True) for a, b in cross]
    kept = [tuple(r["pair"]) for r in crossr if r["saturation_ok"] is not False]   # exclusive set (fixed)

    def make_stat(pairs, tally=None):
        def stat(idx):
            sp = [core.phi(E[a][idx], E[b][idx]) for a, b in same_pairs]
            cp = [core.phi(E[a][idx], E[b][idx]) for a, b in pairs]
            if tally is not None:
                for pr, x in zip(pairs, cp):
                    tally[pr] += not math.isfinite(x)
            cpf = [x for x in cp if math.isfinite(x)]
            if any(not math.isfinite(x) for x in sp) or not cpf:
                return math.nan
            return float(np.mean(sp) - np.mean(cpf))
        return stat

    allidx = np.arange(len(d.case_ids))
    phis = lambda pairs: [r["phi"] for r in crossr if tuple(r["pair"]) in pairs and math.isfinite(r["phi"])]
    kp, ap = phis(set(kept)), phis(set(cross))
    res = {"class": cls, "invalid": invalid, "same_pairs": same, "cross_pairs": crossr,
           "n_cases": len(allidx), "n_findings": int(len(np.unique(d.findings))),
           "n_dropped_unanswered": n_before - len(allidx), "models_in_comparison": involved,
           "mean_same": float(np.mean([r["phi"] for r in same])) if all(math.isfinite(r["phi"]) for r in same) else math.nan,
           "mean_cross": float(np.mean(kp)) if kp else math.nan, "n_cross_defined": len(kp), "n_cross": len(cross),
           "median_cross": float(statistics.median(kp)) if kp else math.nan,
           "cross_failing_saturation": [r["pair"] for r in crossr if r["saturation_ok"] is False],
           "mean_cross_inclusive": float(np.mean(ap)) if ap else math.nan}
    res["difference"] = make_stat(kept)(allidx) if kept else math.nan
    res["difference_inclusive"] = make_stat(cross)(allidx)
    if th["n_boot"]:
        if kept:
            tally = {pr: 0 for pr in kept}
            res["ci_findings"] = core.boot_ci(make_stat(kept, tally), len(allidx), d.findings, th["n_boot"], th["seed"],
                                              "findings", th.get("ci_method", "percentile"), jack_stat=make_stat(kept))
            res["cross_undefined_share"] = {f"{a} / {b}": n / th["n_boot"] for (a, b), n in tally.items()}
            res["ci_cases"] = core.boot_ci(make_stat(kept), len(allidx), d.findings, th["n_boot"], th["seed"], "cases", th.get("ci_method", "percentile"))
        res["ci_findings_inclusive"] = core.boot_ci(make_stat(cross), len(allidx), d.findings, th["n_boot"], th["seed"], "findings", th.get("ci_method", "percentile"))
    res["refute_point_threshold"] = th["p1_refute_point_threshold"]
    res["decision"], res["decision_reason"] = p1_decision(res, th, pilot)
    return res


def p1_decision(r, th, pilot=False):
    """Categories fixed in PREREG.md section 11 (2026-11-26). In pilot mode no verdict is issued."""
    if pilot and th.get("pilot_no_verdicts", True):
        return "no verdict (descriptive pilot)", "BFCL alone is a descriptive pilot (PREREG section 11)"
    if th["saturation_min_errors"] is None:
        return "threshold not set", "saturation_min_errors is not set"
    if any(s["saturation_ok"] is not True for s in r["same_pairs"]):
        return "inconclusive", "saturation rule fails for a same-family pair"
    diff = r["difference"]
    if not math.isfinite(diff):
        return "inconclusive", "difference undefined (no cross-family pair passes saturation, or phi undefined)"
    t = th["p1_refute_point_threshold"]
    if diff <= 0:
        return "refuted", "point estimate <= 0"
    if t is None:
        return "threshold not set", "p1_refute_point_threshold is not set"
    if diff < t:
        return "refuted", f"point estimate < {t}"
    if "ci_findings" not in r:
        return "threshold not set", "n_boot is not set (no CI)"
    lo, hi = r["ci_findings"]["lo"], r["ci_findings"]["hi"]
    if not (math.isfinite(lo) and math.isfinite(hi)):
        return "inconclusive", "CI undefined (no bootstrap resample gave a defined difference)"
    if lo <= 0 <= hi:
        return "inconclusive", f"CI includes 0 and point estimate >= {t}"
    above = sum(s["phi"] > r["median_cross"] for s in r["same_pairs"])
    if above == len(r["same_pairs"]):
        return "supported", "CI excludes 0 and both same-family pairs exceed the median cross-family phi"
    if above == 1:
        return "partially supported", "CI excludes 0 but only one same-family pair exceeds the median cross-family phi"
    return "not supported", "CI excludes 0 but neither same-family pair exceeds the median cross-family phi"


def p1_extended(ds, same_pairs, cross_pairs, th, invalid="error", cls="fail", pilot=False):
    """P1-extended (PREREG s11 2026-12-15, pre-registered secondary): mean phi over the interpretable same-family
    pairs minus mean phi over the interpretable cross-family pairs. 'Interpretable' = passes the saturation rule
    (>= saturation_min_errors errors per model), decided on the full data and held fixed in the bootstrap (as P1).
    Common cases: those every model in any listed pair answered, except that PAIRWISE_MODEL's missing cases are dropped
    from its own pairs only (s11 2026-12-25; its errors are nan there and phi drops them, in every resample too).
    Same CI machinery and thresholds as P1."""
    involved = sorted({x for p in list(same_pairs) + list(cross_pairs) for x in p})
    n_before = int((ds.labels == cls).sum())
    ds = ds.subset(ds.answered([m for m in involved if m != PAIRWISE_MODEL]))
    d = _cls(ds, cls)
    E = {m: d.errors(m, invalid) for m in involved}
    th0 = {**th, "n_boot": 0}                     # pair-level CIs are in the exploratory every-pair table
    same = [pair_result(ds, a, b, cls, th0, invalid, null=False) for a, b in same_pairs]
    cross = [pair_result(ds, a, b, cls, th0, invalid, null=False) for a, b in cross_pairs]
    s_int = [tuple(r["pair"]) for r in same if r["saturation_ok"] is True]
    c_int = [tuple(r["pair"]) for r in cross if r["saturation_ok"] is True]

    def make_stat(tally=None):
        def stat(idx):
            sp = [core.phi(E[a][idx], E[b][idx]) for a, b in s_int]
            cp = [core.phi(E[a][idx], E[b][idx]) for a, b in c_int]
            if tally is not None:
                for pr, x in zip(c_int, cp):
                    tally[pr] += not math.isfinite(x)
            cpf = [x for x in cp if math.isfinite(x)]
            if not sp or any(not math.isfinite(x) for x in sp) or not cpf:
                return math.nan
            return float(np.mean(sp) - np.mean(cpf))
        return stat

    allidx = np.arange(len(d.case_ids))
    cphi = [r["phi"] for r in cross if tuple(r["pair"]) in set(c_int) and math.isfinite(r["phi"])]
    res = {"class": cls, "invalid": invalid, "same_pairs": same, "cross_pairs": cross,
           "same_interpretable": [list(p) for p in s_int], "n_cross_interpretable": len(c_int),
           "n_same": len(same_pairs), "n_cross": len(cross_pairs), "models_in_comparison": involved,
           "n_cases": len(allidx), "n_findings": int(len(np.unique(d.findings))),
           "n_dropped_unanswered": n_before - len(allidx),
           "mean_same": float(np.mean([r["phi"] for r in same if tuple(r["pair"]) in set(s_int)])) if s_int else math.nan,
           "mean_cross": float(np.mean(cphi)) if cphi else math.nan,
           "median_cross": float(statistics.median(cphi)) if cphi else math.nan,
           "refute_point_threshold": th["p1_refute_point_threshold"]}
    res["difference"] = make_stat()(allidx)
    if th["n_boot"] and s_int and c_int:
        tally = {pr: 0 for pr in c_int}
        res["ci_findings"] = core.boot_ci(make_stat(tally), len(allidx), d.findings, th["n_boot"], th["seed"], "findings",
                                          th.get("ci_method", "percentile"), jack_stat=make_stat())
        res["cross_undefined_share"] = {f"{a} / {b}": n / th["n_boot"] for (a, b), n in tally.items() if n}
        res["ci_cases"] = core.boot_ci(make_stat(), len(allidx), d.findings, th["n_boot"], th["seed"], "cases",
                                       th.get("ci_method", "percentile"))
    res["decision"], res["decision_reason"] = p1_extended_decision(res, th, pilot)
    return res


def p1_extended_decision(r, th, pilot=False):
    """PREREG s11 2026-12-15, in its order: fewer than 3 interpretable same-family pairs -> inconclusive; point
    estimate <= 0 or < threshold -> refuted; CI includes 0 -> inconclusive; CI excludes 0 and a strict majority of the
    interpretable same-family pairs exceed the median interpretable cross-family phi -> supported; at least one but
    not a strict majority -> partially supported; none -> not supported. No verdict in pilot mode."""
    if pilot and th.get("pilot_no_verdicts", True):
        return "no verdict (descriptive pilot)", "BFCL alone is a descriptive pilot (PREREG section 11)"
    if th["saturation_min_errors"] is None:
        return "threshold not set", "saturation_min_errors is not set"
    n_int = len(r["same_interpretable"])
    if n_int < 3:
        return "inconclusive", f"fewer than 3 interpretable same-family pairs ({n_int})"
    diff, t = r["difference"], th["p1_refute_point_threshold"]
    if not math.isfinite(diff):
        return "inconclusive", "difference undefined"
    if diff <= 0:
        return "refuted", "point estimate <= 0"
    if t is None:
        return "threshold not set", "p1_refute_point_threshold is not set"
    if diff < t:
        return "refuted", f"point estimate < {t}"
    if "ci_findings" not in r:
        return "threshold not set", "n_boot is not set (no CI)"
    lo, hi = r["ci_findings"]["lo"], r["ci_findings"]["hi"]
    if not (math.isfinite(lo) and math.isfinite(hi)):
        return "inconclusive", "CI undefined"
    if lo <= 0 <= hi:
        return "inconclusive", f"CI includes 0 and point estimate >= {t}"
    phi = {tuple(p["pair"]): p["phi"] for p in r["same_pairs"]}
    above = sum(phi[tuple(p)] > r["median_cross"] for p in r["same_interpretable"])
    if 2 * above > n_int:
        return "supported", f"CI excludes 0 and {above} of {n_int} interpretable same-family pairs exceed the median"
    if above >= 1:
        return "partially supported", f"CI excludes 0 but only {above} of {n_int} interpretable same-family pairs exceed the median"
    return "not supported", f"CI excludes 0 but none of {n_int} interpretable same-family pairs exceeds the median"


def p2(ds, majority, th, invalid="error"):
    """P2: majority vote vs best single model vs independence-predicted majority (balanced accuracy).
    invalid='error' (primary): invalid = wrong vote. invalid='exclude': majority over valid votes, ties dropped."""
    have = np.all([np.array([x is not None for x in ds.verdicts[m]]) for m in majority], axis=0)
    d = ds.subset(have)
    C = np.array([1 - d.errors(m, invalid) for m in majority])  # 1 correct, 0 wrong, nan excluded
    labels = d.labels
    nvalid = (~np.isnan(C)).sum(axis=0)
    ncorrect = np.nansum(C, axis=0)
    ties = (2 * ncorrect == nvalid) | (nvalid == 0)

    def abc(idx):
        Ci, li = C[:, idx], labels[idx]
        maj = np.where(ties[idx], np.nan, (2 * ncorrect[idx] > nvalid[idx]).astype(float))
        a = core.balanced_accuracy(maj, li)
        bs = [core.balanced_accuracy(row, li) for row in Ci]
        b = max(bs) if all(math.isfinite(x) for x in bs) else math.nan
        c = core.independent_majority_ba(Ci, li)
        return a, b, c

    a, b, c = abc(np.arange(len(labels)))
    res = {"n_cases": int(len(labels)), "n_findings": int(len(np.unique(d.findings))),
           "n_dropped_missing": int((~have).sum()), "n_majority_ties_dropped": int(ties.sum()),
           "invalid": invalid, "majority_ba": a, "best_single_ba": b,
           "best_single_model": _best_model(majority, [core.balanced_accuracy(r, labels) for r in C]),
           "independent_majority_ba": c, "observed_gain": a - b, "independent_gain": c - b,
           "errors": _error_counts(d, majority, invalid)}
    frac = th["p2_max_fraction_of_independent_gain"]
    res["prediction_holds"] = None if frac is None else bool(a - b <= frac * (c - b))
    res["decision"] = "threshold not set"
    if th["n_boot"]:
        gain = lambda idx: (lambda t: t[0] - t[1])(abc(idx))
        res["ci_observed_gain"] = core.boot_ci(gain, len(labels), d.findings, th["n_boot"], th["seed"], "findings",
                                               th.get("ci_method", "percentile"))
        res["ci_observed_gain_cases"] = core.boot_ci(gain, len(labels), d.findings, th["n_boot"], th["seed"], "cases",
                                                     th.get("ci_method", "percentile"))
        res["decision"] = p2_decision(a - b, c - b, res["ci_observed_gain"]["hi"], frac)
    return res


def _best_model(models, bas):
    """The model with the highest balanced accuracy; None when any is undefined (as b is then undefined)."""
    if not all(math.isfinite(x) for x in bas):
        return None
    return models[int(np.argmax(bas))]


def p2_decision(observed_gain, predicted_gain, ci_hi, frac):
    """PREREG section 11 (2026-11-26): supported if observed <= frac*predicted and CI upper < predicted;
    refuted if CI upper >= predicted; otherwise inconclusive."""
    if frac is None:
        return "threshold not set"
    if not (math.isfinite(ci_hi) and math.isfinite(predicted_gain) and math.isfinite(observed_gain)):
        return "inconclusive"
    if ci_hi >= predicted_gain:
        return "refuted"
    if observed_gain <= frac * predicted_gain:
        return "supported"
    return "inconclusive"


def p3(ds, majority, th, glm="glm-5.2", invalid="error"):
    """P3: glm-5.2 FAIL-class recall minus the median FAIL-class recall of the other majority models."""
    n_before = int((ds.labels == "fail").sum())
    ds = ds.subset(ds.answered(majority))          # common cases for this comparison
    d = _cls(ds, "fail")
    others = [m for m in majority if m != glm]
    R = {m: 1 - d.errors(m, invalid) for m in [glm] + others}

    def margin(idx):
        """NaN if any model's recall is undefined on idx (review-2 #8): statistics.median over a list holding NaN
        depends on list order."""
        rec = [_rate(R[m][idx]) for m in [glm] + others]
        if not all(math.isfinite(x) for x in rec):
            return math.nan
        return float(rec[0] - statistics.median(rec[1:]))

    allidx = np.arange(len(d.case_ids))
    res = {"n_cases": len(allidx), "n_findings": int(len(np.unique(d.findings))),
           "n_dropped_unanswered": n_before - len(allidx), "invalid": invalid,
           "recall": {m: float(np.nanmean(R[m])) for m in R}, "margin": margin(allidx),
           "errors": {m: v["fail"] for m, v in _error_counts(d, [glm] + others, invalid).items()},
           "n_valid": {m: int(np.isfinite(R[m]).sum()) for m in R}}
    t = th["p3_min_margin"]
    res["prediction_holds"] = None if t is None else bool(res["margin"] >= t)
    if th["n_boot"]:
        res["ci_findings"] = core.boot_ci(margin, len(allidx), d.findings, th["n_boot"], th["seed"], "findings", th.get("ci_method", "percentile"))
        res["ci_cases"] = core.boot_ci(margin, len(allidx), d.findings, th["n_boot"], th["seed"], "cases", th.get("ci_method", "percentile"))
    return res


def _error_counts(ds, models, invalid):
    """Errors per model and class on ds (PREREG section 8): invalid answers count as errors when invalid='error'
    and are left out when invalid='exclude'; the number of invalid answers is reported either way."""
    out = {}
    for m in models:
        e = ds.errors(m, invalid)
        out[m] = {cls: int(np.nansum(e[ds.labels == cls])) for cls in ("fail", "pass")}
        out[m]["invalid"] = int(sum(x == "invalid" for x in ds.verdicts[m]))
    return out


def per_model(ds, models, th=None, invalid="error"):
    """Per-model table (DESIGN 7.4; not in PREREG, so reported as exploratory): accuracy, balanced accuracy,
    FAIL and PASS recall, each with a findings-level CI; recall on each FAIL stratum and false-fail rate on
    each PASS (control) stratum, with n; invalid count."""
    nb = (th or {}).get("n_boot") or 0
    out = {}
    for m in models:
        e = ds.errors(m, invalid)
        ok = ~np.isnan(e)
        fail, pas = ds.labels == "fail", ds.labels == "pass"
        stats = {
            "accuracy": lambda idx: float(1 - np.nanmean(e[idx])) if np.isfinite(e[idx]).any() else math.nan,
            "balanced_accuracy": lambda idx: core.balanced_accuracy(1 - e[idx], ds.labels[idx]),
            "fail_recall": lambda idx: _rate(1 - e[idx][fail[idx]]),
            "pass_recall": lambda idx: _rate(1 - e[idx][pas[idx]]),
        }
        r = {"n": int(ok.sum()), "n_fail": int((ok & fail).sum()), "n_pass": int((ok & pas).sum()),
             "n_findings": int(len(np.unique(ds.findings[ok]))),           # report labels only (s11 2026-12-17)
             "n_findings_fail": int(len(np.unique(ds.findings[ok & fail]))),
             "n_findings_pass": int(len(np.unique(ds.findings[ok & pas]))),
             "invalid": int(sum(x == "invalid" for x in ds.verdicts[m]))}
        allidx = np.arange(len(e))
        for k, fn in stats.items():
            r[k] = fn(allidx)
            if nb:
                r["ci_" + k] = core.boot_ci(fn, len(e), ds.findings, nb, th["seed"], "findings", th.get("ci_method", "percentile"))
        r["strata"] = {}
        if ds.stratum is not None:
            for st in sorted(set(ds.stratum)):
                sel = (ds.stratum == st) & ok
                cls = set(ds.labels[ds.stratum == st])
                if not sel.any() or len(cls) != 1:
                    continue
                cls = cls.pop()
                if cls == "fail":
                    r["strata"][st] = {"class": "fail", "metric": "recall", "value": _rate(1 - e[sel]), "n": int(sel.sum())}
                elif cls == "pass":
                    r["strata"][st] = {"class": "pass", "metric": "false-fail rate", "value": _rate(e[sel]), "n": int(sel.sum())}
        out[m] = r
    return out


def _rate(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return float(x.mean()) if len(x) else math.nan


def pooled_pair(ds, a, b, th, invalid="error"):
    """Phi and kappa on error indicators pooled over both classes (DESIGN 7.4; exploratory), findings-level CI."""
    ea, eb = ds.errors(a, invalid), ds.errors(b, invalid)
    both = ~(np.isnan(ea) | np.isnan(eb))
    out = {"pair": [a, b], "n_cases": int(both.sum()), "n_findings": int(len(np.unique(ds.findings[both]))),
           "errors_a": int(np.nansum(ea[both])), "errors_b": int(np.nansum(eb[both])),
           "phi": core.phi(ea, eb), "kappa": core.kappa(ea, eb)}
    if th.get("n_boot"):
        out["ci_findings"] = core.boot_ci(lambda idx: core.phi(ea[idx], eb[idx]), len(ea), ds.findings, th["n_boot"],
                                          th["seed"], "findings", th.get("ci_method", "percentile"))
    return out


def always_fail_baseline(ds):
    f = ds.labels == "fail"
    return {"accuracy": float(f.mean()), "balanced_accuracy": 0.5, "n": int(len(f))}


def p1_disattenuated(d1, d2, same_pairs, cross_pairs, th, invalid="error", cls="fail", not_estimable=(), pairwise=None):
    """PREREG s11 2026-12-27 (a), sensitivity: mean phi / sqrt(r_a r_b) over the same-family pairs minus the cross-family
    pairs; r_m = retest phi of model m (d1 run 1, d2 replicate 2). d1, d2: the same cases in the same order. The primary's
    cases: those every involved model answered in run 1 (pairwise: the model whose missing cases leave only its own pairs).
    Retained pairs (saturation rule; ceiling estimable) are decided on the full data and held fixed in the bootstrap, where
    phi and both retests are recomputed. No category."""
    assert d1.case_ids == d2.case_ids
    pairs = [("same", tuple(p)) for p in same_pairs] + [("cross", tuple(p)) for p in cross_pairs]
    involved = sorted({m for _, p in pairs for m in p})
    keep = d1.answered([m for m in involved if m != pairwise]) & (d1.labels == cls)
    d1, d2 = d1.subset(keep), d2.subset(keep)
    E1, E2 = ({m: d.errors(m, invalid) for m in involved} for d in (d1, d2))
    allidx = np.arange(len(d1.case_ids))
    retest = {m: math.nan if m in not_estimable else core.phi(E1[m], E2[m]) for m in involved}
    kept, dropped = {"same": [], "cross": []}, []
    for kind, (a, b) in pairs:
        if pair_result(d1, a, b, cls, {**th, "n_boot": 0}, invalid)["saturation_ok"] is not True:
            dropped.append((kind, (a, b), "saturation"))
        elif a in not_estimable or b in not_estimable:
            dropped.append((kind, (a, b), "marked"))
        elif not (retest[a] > 0 and retest[b] > 0):               # undefined (nan) or <= 0
            dropped.append((kind, (a, b), "ceiling"))
        else:
            kept[kind].append((a, b))

    def ratio(idx, r):
        def one(a, b):
            for m in (a, b):
                if m not in r:
                    r[m] = core.phi(E1[m][idx], E2[m][idx])
            return core.phi(E1[a][idx], E1[b][idx]) / math.sqrt(r[a] * r[b]) if r[a] > 0 and r[b] > 0 else math.nan
        return one

    def make_stat(disattenuate, tally=None):
        def stat(idx):
            one = ratio(idx, {}) if disattenuate else lambda a, b: core.phi(E1[a][idx], E1[b][idx])
            sp, cp = [one(*p) for p in kept["same"]], [one(*p) for p in kept["cross"]]
            if tally is not None:
                for p, x in zip(kept["cross"], cp):
                    tally[p] += not math.isfinite(x)
            cp = [x for x in cp if math.isfinite(x)]
            if not sp or not cp or not all(map(math.isfinite, sp)):
                return math.nan
            return float(np.mean(sp) - np.mean(cp))
        return stat

    full = ratio(allidx, {})
    rows = [{"kind": k, "pair": p, "phi": core.phi(E1[p[0]], E1[p[1]]), "ratio": full(*p),
             "ceiling": math.sqrt(retest[p[0]] * retest[p[1]])} for k in ("same", "cross") for p in kept[k]]
    res = {"class": cls, "invalid": invalid, "n_cases": len(allidx), "n_findings": int(len(np.unique(d1.findings))),
           "n_same": len(same_pairs), "n_cross": len(cross_pairs), "kept": kept, "dropped": dropped, "retest": retest,
           "pairs": rows, "estimable": bool(kept["same"] and kept["cross"]),
           "difference": make_stat(True)(allidx), "phi_difference": make_stat(False)(allidx)}
    if th["n_boot"] and res["estimable"]:
        method = th.get("ci_method", "percentile")
        tally = {p: 0 for p in kept["cross"]}
        for key, dis in (("", True), ("phi_", False)):
            for level in ("findings", "cases"):
                res[f"{key}ci_{level}"] = core.boot_ci(
                    make_stat(dis, tally if dis and level == "findings" else None), len(allidx), d1.findings, th["n_boot"],
                    th["seed"], level, method, jack_stat=make_stat(dis))
        res["cross_undefined_share"] = {p: n / th["n_boot"] for p, n in tally.items() if n}
    return res
