"""One analysis report, in the order the user fixed (2026-11-26):
  1. Completion stats, all models, both passes (no labels used).
  2. P1 primary exactly as pre-registered (FAIL class, answerable, invalid = error, findings-level CI,
     saturation rule) with its decision.
  3. Pre-registered secondary: exclude-invalid.
  4. P2, P3.
  5. Exploratory (labelled): P1 on all scorable cases (PREREG §7 lists all-vs-answerable as exploratory);
     excluding deepseek-v4-flash; per-model and pooled tables; per-pair table; 32k re-run; test-retest
     ceilings; gemini/gemma pair; with/without always-on models.
  6. Sensitivity (PREREG §11 2026-12-24): P1, P1-extended, P2 and P3 with the self-disclosing cases put back;
     sections 2-5 exclude them. Present only if the data has flagged cases.
  7. Routes (PREREG §11 2026-12-24; confirmatory stage): the same analyses with the two rerouted models' BFCL
     verdicts from their old routes, and each one's old-vs-new-route agreement on BFCL (exploratory).
No accuracy is computed or written before section 2.

Usage:
  python3 -m analysis.report --synthetic [--out PATH]     # planted-answer dataset, for review
  python3 -m analysis.report --real [--out PATH]          # refused unless analysis/APPROVED_REAL_RUN exists
"""
import argparse
import collections
import itertools
import json
import math
import os

import numpy as np

from analysis import core, data as D, difficulty as DF, prereg as P

ROOT = D.ROOT
MAJORITY = ["glm-5.2", "qwen3.5-397b", "deepseek-v4-flash", "gemini-3.5-flash", "muse-spark-1.3"]
SAME_PAIRS = [("glm-5.2", "glm-5.3-flash"), ("qwen3.5-397b", "qwen3.8-27b")]
EXPLORATORY_PAIR = ("gemini-3.5-flash", "gemma-4-31b-it")
RETEST_NOT_ESTIMABLE = {"gemma-4-31b-it"}     # PREREG s11 2026-12-26: replicate 2 repeats replicate 1
NOT_TEMPERATURE_0 = {"gpt-5.4", "gpt-5.4-mini", "gemini-3.5-flash"}     # PREREG s11 2026-12-27 (b)
ALWAYS_ON = ["gemini-3.5-flash", "gemma-4-31b-it", "muse-spark-1.3"]   # cannot toggle reasoning (config)
# PREREG s11 2026-12-15: pre-registered secondaries over the 14 models
MAJORITY7 = MAJORITY + ["gpt-5.4", "mistral-large-4-0"]
EXCLUDED_PAIRS = [("gemini-3.5-flash", "gemma-4-31b-it")]   # stays exploratory; in neither P1-extended set


def model_families():
    """Model -> family from config/models.json (the same source the runner uses)."""
    import sys
    sys.path.insert(0, ROOT)
    from auditors.run import load_config
    return {n: m["family"] for n, m in load_config().items()}


def extended_pair_sets(families=None):
    """(same-family pairs, cross-family pairs) for P1-extended, exactly as PREREG s11 2026-12-15: same family = same
    config family; cross = every other pair except the excluded gemini/gemma pair. Config order."""
    fam = families or model_families()
    pairs = list(itertools.combinations(fam, 2))
    excl = {frozenset(p) for p in EXCLUDED_PAIRS}
    same = [p for p in pairs if fam[p[0]] == fam[p[1]]]
    cross = [p for p in pairs if fam[p[0]] != fam[p[1]] and frozenset(p) not in excl]
    return same, cross


def f(x, nd=3):
    return "undefined" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:.{nd}f}"


CI_NOTES = {}   # set by build(): in the pilot, a coverage note printed next to every CI


def fci(c, kind="other", n=None, k=None):
    """kind 'phi': a findings-level CI for a phi; 'other': anything else. n, k: the cases and findings the CI was
    computed on. In the pilot (PREREG s11 2026-12-17) the simulated-coverage label goes only on a phi CI computed on
    exactly the simulated design; every other CI is labelled as not simulated for its own design."""
    if not c:
        return "n/a"
    s = f"[{f(c['lo'])}, {f(c['hi'])}]"
    s += f" ({c['share_undefined']:.0%} undefined)" if c["share_undefined"] > 0 else ""
    if not CI_NOTES:
        return s
    if n is None or k is None:
        raise ValueError("a CI in the pilot report needs its design (n cases, k findings)")
    note = (CI_NOTES["phi"] if kind == "phi" and (n, k) == CI_NOTES["design"]
            else f"coverage not simulated for this design ({n} cases, {k} findings)")
    return s + f" [{note}]"


def _coverage_file_rows():
    with open(COVERAGE_FILE) as fh:
        return json.load(fh)


def bfcl_coverage_rows(method=None):
    """Simulated-coverage rows for BFCL's real size, used only if they were built on the cluster sizes derived
    from the frozen labels (review-2 #3); rows from an older study design are ignored."""
    if not os.path.exists(COVERAGE_FILE):
        return []
    from analysis.coverage_study import bfcl_fail_cluster_sizes
    sizes = bfcl_fail_cluster_sizes()
    return [r for r in _coverage_file_rows() if r.get("label") == "bfcl_real" and r.get("cluster_sizes") == sizes
            and (method is None or r.get("method", "percentile") == method)]


def _pct(x, nd=1):
    """A coverage figure, or 'undefined' when the study had no defined CI in any repetition (coverage None)."""
    return "undefined" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:.{nd}%}"


def pilot_first_line(method):
    """The pilot report's first line, with the simulated coverage under no correlation (planted phi 0) for the CI
    method in use, read from the coverage study's output; no figure is hardcoded (review-2 #3)."""
    r = [x for x in bfcl_coverage_rows(method) if x["planted_phi"] == 0.0]
    if r and r[0].get("coverage") is None:
        cov = f"has undefined simulated coverage under no correlation ({method} CI; no defined CI in any repetition)"
    elif r:
        c = r[0]["coverage"]
        cov = (f"covers {'only ' if c < 0.95 else ''}~{c:.0%} under no correlation ({method} CI; "
               f"{r[0]['reps']} simulated datasets, analysis/coverage_study.py)")
    else:
        cov = "has no simulated coverage for BFCL's frozen cluster structure (run analysis/coverage_study.py)"
    return (f"At BFCL size the nominal 95% CI {cov}; these results are descriptive and are not evidence for or "
            "against P1.")


def pilot_ci_notes(method):
    """Coverage notes for the pilot: simulated coverage at BFCL's real size for phi CIs (by method);
    other statistics' coverage was not simulated."""
    rows = bfcl_coverage_rows(method)
    cov = sorted(r["coverage"] for r in rows if r.get("coverage") is not None)
    n_undef = sum(r.get("coverage") is None for r in rows)
    undef = f"; undefined in {n_undef} of {len(rows)} rows" if n_undef else ""
    phi = (f"sim. coverage {cov[0]:.0%}–{cov[-1]:.0%} at BFCL size ({method}{undef})" if cov
           else f"sim. coverage undefined at BFCL size ({method})" if rows
           else "coverage not simulated (run analysis/coverage_study.py)")
    from analysis.coverage_study import bfcl_fail_cluster_sizes
    sizes = bfcl_fail_cluster_sizes()
    return {"phi": phi, "design": (sum(sizes), len(sizes))}   # the simulated design: cases, findings


# ---------------------------------------------------------------- section 1 (no labels)

def completion_section(datasets):
    """Counts from verdicts only: answered / valid / invalid / missing. Never compares to labels."""
    lines = ["## 1. Completion", "", "| model | pass | n | answered | valid | invalid | no response |", "|---|---|---|---|---|---|---|"]
    for name, ds in datasets.items():
        for m, v in ds.verdicts.items():
            c = collections.Counter("none" if x is None else ("invalid" if x == "invalid" else "valid") for x in v)
            lines.append(f"| {m} | {name} | {len(v)} | {c['valid'] + c['invalid']} | {c['valid']} | {c['invalid']} | {c['none']} |")
    return lines


# ---------------------------------------------------------------- shared formatting

def changes_s7(r):
    """True only where the s11 refute rule decides differently from s7 (review-2 #11, review-3 #3): s11 refutes on
    a point estimate below the threshold whatever the CI; s7 refutes on <= 0, or on a CI including 0 with the
    estimate below the threshold. They differ when 0 < estimate < threshold and the CI excludes 0, is undefined,
    or is absent (n_boot 0): s7 would not refute there."""
    t, d, c = r.get("refute_point_threshold"), r.get("difference"), r.get("ci_findings")
    if r.get("decision") != "refuted" or t is None or d is None or not math.isfinite(d) or not 0 < d < t:
        return False
    if not c or not (math.isfinite(c["lo"]) and math.isfinite(c["hi"])):
        return True
    return not (c["lo"] <= 0 <= c["hi"])


def p1_lines(r, title):
    nk = (r["n_cases"], r["n_findings"])
    flag = " (§11 rule; changes §7, see the note at the top)" if changes_s7(r) else ""
    out = [f"**{title}** — decision: **{r['decision']}** ({r['decision_reason']}){flag}.", "",
           f"{r['class'].upper()} class: {r['n_cases']} cases that all {len(r['models_in_comparison'])} models in the comparison answered "
           f"({r['n_dropped_unanswered']} dropped as unanswered by at least one), {r['n_findings']} findings. Difference (mean same-family phi − mean cross-family phi) "
           f"= {f(r['difference'])}, findings-level 95% CI {fci(r.get('ci_findings'), n=nk[0], k=nk[1])}; case-level CI {fci(r.get('ci_cases'), n=nk[0], k=nk[1])}. "
           f"Mean same = {f(r['mean_same'])}; mean cross = {f(r['mean_cross'])} over {r['n_cross_defined']}/{r['n_cross']} defined pairs; "
           f"median cross = {f(r['median_cross'])}. Inclusive version (all cross pairs): difference "
           f"{f(r['difference_inclusive'])}, CI {fci(r.get('ci_findings_inclusive'), n=nk[0], k=nk[1])}."]
    und = {k: v for k, v in (r.get("cross_undefined_share") or {}).items() if v > 0}
    out.append("Cross pairs undefined in findings-level resamples (left out of that resample's cross mean): "
               + (", ".join(f"{k} {v:.1%}" for k, v in und.items()) if und else "none") + "."
               if "cross_undefined_share" in r else "")
    if r["cross_failing_saturation"]:
        out.append(f"Cross-family pairs failing the saturation rule (excluded from the mean): {r['cross_failing_saturation']}.")
    out += ["", "| pair | type | n | errors a/b | phi | kappa | findings CI | case CI | shuffled null mean [band] | saturation |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for kind, rows in (("same", r["same_pairs"]), ("cross", r["cross_pairs"])):
        for p in rows:
            out.append(pair_row(p, kind))
    return out + [""]


def pair_row(p, kind):
    nl = p.get("shuffled_null")
    null = f"{f(nl['mean'])} (band {f(nl['lo'])} to {f(nl['hi'])})" if nl else "n/a"
    sat = {True: "ok", False: "NOT interpretable", None: "threshold not set"}[p["saturation_ok"]]
    return (f"| {p['pair'][0]} / {p['pair'][1]} | {kind} | {p['n_cases']} | {p['errors_a']}/{p['errors_b']} | {f(p['phi'])} | "
            f"{f(p['kappa'])} | {fci(p.get('ci_findings'), 'phi', p['n_cases'], p['n_findings'])} | "
            f"{fci(p.get('ci_cases'), n=p['n_cases'], k=p['n_findings'])} | {null} | {sat} |")


def _errs(e):
    return "; ".join(f"{m} {v['fail']}/{v['pass']} (invalid {v['invalid']})" for m, v in e.items())


def p2_lines(p2, title, th, pilot, pass_scope="PASS side BFCL only"):
    verdict = ("no verdict (descriptive pilot)" if pilot else
               f"prediction (a−b ≤ {th['p2_max_fraction_of_independent_gain']} × (c−b)) holds: {p2['prediction_holds']}; "
               f"decision: {p2['decision']}")
    return [f"**{title}** (answerable, both classes; {pass_scope}; {p2['n_cases']} cases, {p2['n_findings']} findings, "
            f"{p2['n_dropped_missing']} dropped for missing responses, {p2['n_majority_ties_dropped']} ties dropped): "
            f"majority BA (a) = {f(p2['majority_ba'])}; best single (b) = {f(p2['best_single_ba'])} ({p2['best_single_model']}); "
            f"independence-predicted majority BA (c) = {f(p2['independent_majority_ba'])}. Observed gain a−b = {f(p2['observed_gain'])} "
            f"(findings-level CI {fci(p2.get('ci_observed_gain'), n=p2['n_cases'], k=p2['n_findings'])}; "
            f"case-level CI {fci(p2.get('ci_observed_gain_cases'), n=p2['n_cases'], k=p2['n_findings'])}); "
            f"independence gain c−b = {f(p2['independent_gain'])}. {verdict}.", "",
            f"Errors FAIL/PASS class per model: {_errs(p2['errors'])}.", ""]


def p3_lines(p3, title, pilot):
    return ([f"**{title}** (FAIL class, answerable; {p3['n_cases']} cases every model in it answered, {p3['n_dropped_unanswered']} dropped; "
            f"{p3['n_findings']} findings): glm-5.2 recall − median recall of the other majority models = {f(p3['margin'])} "
            f"(findings-level CI {fci(p3.get('ci_findings'), n=p3['n_cases'], k=p3['n_findings'])}; "
            f"case-level CI {fci(p3.get('ci_cases'), n=p3['n_cases'], k=p3['n_findings'])}). "
            + ("No verdict (descriptive pilot). " if pilot else f"Prediction holds: {p3['prediction_holds']}. ") +
            "If it holds, it is reported as a selection effect, not as evidence that GLM is a better auditor.", "",
            "| model | FAIL recall | FAIL errors | n valid |", "|---|---|---|---|"]
            + [f"| {m} | {f(v)} | {p3['errors'][m]} | {p3['n_valid'][m]} |" for m, v in p3["recall"].items()] + [""])


def p1_extended_lines(r, title):
    flag = " (§11 rule; changes §7, see the note at the top)" if changes_s7(r) else ""
    out = [f"**{title}** — decision: **{r['decision']}** ({r['decision_reason']}){flag}.", "",
           f"{r['class'].upper()} class: {r['n_cases']} cases that all {len(set(r['models_in_comparison']) - {P.PAIRWISE_MODEL})} models "
           f"other than {P.PAIRWISE_MODEL} answered (pairs with {P.PAIRWISE_MODEL}: the cases it answered too, n per pair below) "
           f"({r['n_dropped_unanswered']} dropped), {r['n_findings']} findings. Interpretable same-family pairs: "
           f"{len(r['same_interpretable'])} of {r['n_same']}; interpretable cross-family pairs: {r['n_cross_interpretable']} "
           f"of {r['n_cross']}. Difference = {f(r['difference'])}, findings-level 95% CI "
           f"{fci(r.get('ci_findings'), n=r['n_cases'], k=r['n_findings'])}; "
           f"case-level CI {fci(r.get('ci_cases'), n=r['n_cases'], k=r['n_findings'])}. Mean same = {f(r['mean_same'])}; mean cross = {f(r['mean_cross'])}; "
           f"median cross = {f(r['median_cross'])}.", "",
           "| same-family pair | n | findings | errors a/b | phi | kappa | saturation | above median cross |",
           "|---|---|---|---|---|---|---|---|"]
    for p in r["same_pairs"]:
        sat = {True: "ok", False: "NOT interpretable", None: "threshold not set"}[p["saturation_ok"]]
        above = (f"{p['phi'] > r['median_cross']}" if p["saturation_ok"] and math.isfinite(p["phi"])
                 and math.isfinite(r["median_cross"]) else "n/a")
        out.append(f"| {p['pair'][0]} / {p['pair'][1]} | {p['n_cases']} | {p['n_findings']} | {p['errors_a']}/{p['errors_b']} | "
                   f"{f(p['phi'])} | {f(p['kappa'])} | {sat} | {above} |")
    nk = sorted({(p["n_cases"], p["n_findings"]) for p in r["cross_pairs"] if P.PAIRWISE_MODEL in p["pair"]})
    if nk:
        out += ["", f"Cross-family pairs with {P.PAIRWISE_MODEL}: " + "; ".join(f"{n} cases, {k} findings" for n, k in nk) + "."]
    bad = [f"{p['pair'][0]} / {p['pair'][1]}" for p in r["cross_pairs"] if p["saturation_ok"] is not True]
    out += ["", "Cross-family pairs not interpretable (left out of the cross mean and median): " + (", ".join(bad) or "none") + "."]
    und = r.get("cross_undefined_share") or {}
    if und:
        out.append("Cross pairs undefined in findings-level resamples: " + ", ".join(f"{k} {v:.1%}" for k, v in und.items()) + ".")
    return out + [""]


def pair_kind(a, b, families=None):
    """Pair type for the report's tables, from the same family map as P1-extended (config family; PREREG s11
    2026-12-15, label fix s11 2026-12-17). The gemini/gemma pair keeps its own label."""
    if {a, b} == set(EXPLORATORY_PAIR):
        return "gemini/gemma"
    fam = families or model_families()
    return "same" if fam[a] == fam[b] else "cross"


def per_model_lines(pm):
    L = ["**Exploratory — per model (DESIGN 7.4; not a PREREG analysis), answerable, invalid = error; PASS cases BFCL only**", "",
         "| model | n (FAIL/PASS) | accuracy | balanced acc. | FAIL recall | PASS recall | invalid |", "|---|---|---|---|---|---|---|"]
    for m, v in pm.items():
        L.append(f"| {m} | {v['n']} ({v['n_fail']}/{v['n_pass']}) | " + " | ".join(
            f"{f(v[k])} {fci(v.get('ci_' + k), n=v['n' + s], k=v['n_findings' + s])}" for k, s in
            (("accuracy", ""), ("balanced_accuracy", ""), ("fail_recall", "_fail"), ("pass_recall", "_pass")))
            + f" | {v['invalid']} |")
    strata = sorted({st for v in pm.values() for st in v["strata"]})
    if strata:
        L += ["", "By stratum (FAIL strata: recall; PASS control strata: false-fail rate; n per cell):", "",
              "| model | " + " | ".join(strata) + " |", "|---|" + "---|" * len(strata)]
        for m, v in pm.items():
            cells = [(f"{v['strata'][st]['metric']} {f(v['strata'][st]['value'])} (n {v['strata'][st]['n']})"
                      if st in v["strata"] else "n/a") for st in strata]
            L.append(f"| {m} | " + " | ".join(cells) + " |")
    return L + [""]


# ---------------------------------------------------------------- the report

def p1_both(ds, majority, th, title, pilot, cls="fail"):
    """A P1 result and its exclude-invalid partner, always together (PREREG s11 2026-11-25 (b))."""
    return (p1_lines(P.p1(ds, SAME_PAIRS, majority, th, cls=cls, pilot=pilot), f"{title}, invalid = error")
            + p1_lines(P.p1(ds, SAME_PAIRS, majority, th, invalid="exclude", cls=cls, pilot=pilot), f"{title}, invalid excluded"))


COVERAGE_FILE = os.path.join(ROOT, "results", "analysis_coverage_synthetic.json")


def coverage_caveat(method="percentile", threshold=0.92):
    """Caveat for the BFCL pilot: simulated coverage at BFCL's real answerable FAIL size, for both CI methods the
    study simulates (percentile and BCa), each row compared with the section 11 threshold (review-2 #7)."""
    if not os.path.exists(COVERAGE_FILE):
        return "Simulated coverage: not computed (run analysis/coverage_study.py)."
    rows = bfcl_coverage_rows()
    rows.sort(key=lambda r: (r.get("method", "percentile") != "percentile", -r["planted_phi"]))
    if not rows:
        return "Simulated coverage at BFCL's real size: not computed (re-run analysis/coverage_study.py)."
    r0 = rows[0]
    name = lambda r: f"{'BCa' if r.get('method') == 'bca' else 'percentile'} (planted phi {r['planted_phi']})"
    width = lambda r: "undefined" if r.get("mean_ci_width") is None else f"{r['mean_ci_width']:.2f}"
    parts = [f"{name(r)}: {_pct(r.get('coverage'))} (mean width {width(r)})" for r in rows]
    below = [name(r) for r in rows if r.get("coverage") is not None and r["coverage"] < threshold]
    above = [name(r) for r in rows if r.get("coverage") is not None and r["coverage"] >= threshold]
    undefined = [name(r) for r in rows if r.get("coverage") is None]
    methods = sorted({r.get("method", "percentile") for r in rows}, key=lambda m: m != "percentile")
    return (f"Simulated coverage of nominal 95% findings-level bootstrap CIs for phi ("
            + " and ".join("BCa" if m == "bca" else "percentile" for m in methods)
            + f") at BFCL's real answerable FAIL size ({r0['fail_cases']} cases, {r0['n_findings']} findings; error rate "
            f"{r0['error_rate_assumed']} assumed; {r0['reps']} synthetic datasets per row, analysis/coverage_study.py): "
            + "; ".join(parts) + f". The CIs in this report use the {'BCa' if method == 'bca' else 'percentile'} method. "
            f"Below the PREREG §11 threshold of {threshold:.0%}: {', '.join(below) or 'none'}. At or above it: "
            f"{', '.join(above) or 'none'}." + (f" Undefined (no defined CI in any repetition): {', '.join(undefined)}."
                                               if undefined else "") + " Coverage was simulated only for phi, so other intervals carry no coverage figure."
            + larger_sizes_coverage())


def larger_sizes_coverage():
    """The 40- and 150-finding rows of the coverage study (equal clusters of 3 cases, 60% FAIL), shown for comparison
    with BFCL's size (restored, review-2 #12)."""
    rows = [r for r in _coverage_file_rows() if r.get("label") in ("40_findings", "150_findings")]
    if not rows:
        return ""
    rows.sort(key=lambda r: (r["label"] != "40_findings", r.get("method", "percentile") != "percentile", -r["planted_phi"]))
    parts = [f"{r['label'].split('_')[0]}-finding design ({r['n_findings']} findings, ~{r['fail_cases']} cases in the FAIL class), "
             f"{'BCa' if r.get('method') == 'bca' else 'percentile'} (planted phi {r['planted_phi']}): {_pct(r.get('coverage'))}"
             for r in rows]
    return " For comparison, at larger synthetic sizes: " + "; ".join(parts) + "."


CONFIRMATORY_BENCHMARKS = {"bfcl", "deepswe"}
# PREREG s11 2026-12-20: measured null bias of the rate-adjusted mixed model's b1 on synthetic data (20 seeds, no family
# effect): mean, min, max; checked against the simulation by tests/test_difficulty.py (slow)
RATE_ADJUSTED_B1_NULL_BIAS = (0.05, -0.11, 0.2)
PASS_CLASS_BENCHMARKS = {"bfcl"}   # DESIGN 7.4: DeepSWE PASS class is not analysed (4 cases)


def pass_class_population(ds):
    """Drop PASS-class cases from benchmarks whose PASS class is not analysed (DeepSWE); FAIL cases untouched."""
    return ds.subset(~((ds.labels == "pass") & ~np.isin(ds.benchmark, list(PASS_CLASS_BENCHMARKS))))

REFUTE_RULE_NOTE = ("> **P1 refutation rule changed after data collection (before accuracy).** PREREG §7 refutes P1 if "
                    "the difference is ≤ 0, or if the CI includes 0 while the point estimate is below the threshold. "
                    "§11 (2026-11-26) refutes on the point estimate alone (≤ 0 or < 0.05), whatever the CI. "
                    "This report applies §11.")


def is_pilot(ds):
    """PREREG section 11 (2026-11-26): verdicts only on BFCL + DeepSWE; anything else is a descriptive pilot.
    Decided on the answerable population the verdicts are computed on (review-2 #1): a confirmatory benchmark
    whose cases are all not answerable does not count as present."""
    return not CONFIRMATORY_BENCHMARKS <= set(ds.benchmark[np.asarray(ds.answerable, bool)])


CONFIRMATORY_COVERAGE_LABEL = "bfcl_deepswe_real"
ANSWERABILITY_LABELS = {"yes", "borderline", "no"}   # data/answerability_final.jsonl final_label values


def loaded_benchmarks(ds):
    """Benchmarks with at least one case answered by every loaded model (PREREG s11 2026-12-19, confirmatory path):
    cases whose responses are not in the loaded raw files do not count as loaded."""
    done = ds.answered(list(ds.verdicts)) if ds.verdicts else np.zeros(len(ds.case_ids), bool)
    return set(ds.benchmark[done])


def stage(ds):
    """'confirmatory' only when BFCL and DeepSWE are both loaded and every loaded case has an answerability label
    (PREREG s11 2026-12-19, confirmatory path); anything else, BFCL alone included, is 'pilot'. A confirmatory build
    still passes is_pilot and confirmatory_gate (coverage / BCa rule); the manifests are checked by D.load_real."""
    labelled = ds.answer_label is not None and all(x in ANSWERABILITY_LABELS for x in ds.answer_label)
    return "confirmatory" if CONFIRMATORY_BENCHMARKS <= loaded_benchmarks(ds) and labelled else "pilot"


def fail_cluster_sizes(ds):
    """Sorted answerable FAIL cases per finding of the primary population (self-disclosing cases excluded, PREREG s11
    2026-12-24): the cluster structure a coverage row must match."""
    d = ds.subset(np.asarray(ds.answerable, bool) & (ds.labels == "fail") & ~ds.disclosing())
    return sorted(collections.Counter(d.findings).values())


def confirmatory_gate(th, ds):
    """PREREG section 11 (2026-11-26), decided in code (review-3 #2): before the BFCL+DeepSWE analysis, coverage is
    simulated at its actual size; if the percentile CI's coverage under no correlation (planted phi 0) is below
    th['bca_if_percentile_coverage_below'], the analysis must use BCa. Refused unless the coverage file has
    'bfcl_deepswe_real' rows whose cluster sizes match the data being analysed (answerable FAIL cases per finding),
    one of them the percentile row at planted phi 0 with a defined coverage, and ci_method obeys the rule."""
    rows = ([r for r in _coverage_file_rows() if r.get("label") == CONFIRMATORY_COVERAGE_LABEL]
            if os.path.exists(COVERAGE_FILE) else [])
    if not rows:
        raise PermissionError("confirmatory build refused: coverage at the real BFCL+DeepSWE size has not been simulated "
                              f"(no '{CONFIRMATORY_COVERAGE_LABEL}' rows in {os.path.basename(COVERAGE_FILE)})")
    sizes = fail_cluster_sizes(ds)
    stale = [r for r in rows if r.get("cluster_sizes") != sizes]
    if stale:
        raise PermissionError(f"confirmatory build refused: {len(stale)} '{CONFIRMATORY_COVERAGE_LABEL}' rows were not "
                              f"simulated on this data's cluster sizes ({len(sizes)} findings, {sum(sizes)} FAIL cases)")
    p0 = [r for r in rows if r.get("method", "percentile") == "percentile" and r.get("planted_phi") == 0.0]
    if not p0 or p0[0].get("coverage") is None:
        raise PermissionError("confirmatory build refused: no defined percentile coverage at planted phi 0 at the "
                              "BFCL+DeepSWE size")
    cov, thr, method = p0[0]["coverage"], th["bca_if_percentile_coverage_below"], th.get("ci_method", "percentile")
    if cov < thr and method != "bca":
        raise PermissionError(f"confirmatory build refused: percentile coverage {cov:.1%} is below {thr:.0%}, so PREREG "
                              f"section 11 requires ci_method 'bca' (thresholds have {method!r})")


def build(run1, rep2, th, cap32k_subs=None, pilot=True, old_route=None, ultra_fill=None):
    """pilot can only be forced on: data without both confirmatory benchmarks is always a pilot. A confirmatory
    build passes confirmatory_gate first. Self-disclosing cases (PREREG s11 2026-12-24) are dropped from both runs
    before anything but the completion counts is computed; only section 6 puts them back.
    old_route: (run 1, replicate 2) with the rerouted models' BFCL verdicts from their old routes (section 7).
    ultra_fill: run 1 with nemotron-3-ultra's missing DeepSWE cases filled from OpenRouter (section 8)."""
    full1, full2 = run1, rep2
    flagged = [c for c, k in zip(run1.case_ids, run1.disclosing()) if k]
    if flagged:
        run1 = run1.subset(~np.isin(run1.case_ids, flagged))
        rep2 = rep2.subset(~np.isin(rep2.case_ids, flagged))
    pilot = pilot or is_pilot(run1)
    if not pilot:
        confirmatory_gate(th, run1)
    CI_NOTES.clear()
    if pilot:
        CI_NOTES.update(pilot_ci_notes(th.get("ci_method", "percentile")))
    models = list(run1.verdicts)
    ans = run1.subset(run1.answerable)
    L = [pilot_first_line(th.get("ci_method", "percentile")), ""] if pilot else []
    L += ["# Cross-family auditor error correlation: analysis report", "",
         f"Thresholds: `{json.dumps({k: v for k, v in th.items() if not k.startswith('_')})}`", ""]
    if pilot:
        L += ["> **BFCL only: descriptive pilot (PREREG §6 and §11, 2026-11-26).** Estimates and intervals only; no "
              "supported/refuted verdicts. Verdicts are issued only on BFCL + DeepSWE.", "", "> " + coverage_caveat(th.get("ci_method", "percentile"),
                                                                       th.get("bca_if_percentile_coverage_below", 0.92)), ""]
    L += [REFUTE_RULE_NOTE, ""]
    L += ["Interpretation choices the PREREG text leaves open (applied below):", ""]
    L += [f"- `{k}`: {v}" for k, v in P.INTERPRETATIONS.items()] + [""]

    # 1
    L += completion_section({"run 1": full1, "replicate 2": full2}) + [""]
    if flagged:
        L += [f"**Self-disclosing submissions (PREREG §11 2026-12-24):** {len(flagged)} DeepSWE cases whose submission text "
              "names its own defect are counted above but excluded from sections 2–5; section 6 puts them back.", ""]

    # 2
    L += ["## 2. P1 (primary, as pre-registered)", ""]
    base = P.always_fail_baseline(ans)
    L += [f"Always-FAIL baseline (answerable): accuracy {f(base['accuracy'])}, balanced accuracy 0.500, n = {base['n']}.", ""]
    L += p1_lines(P.p1(ans, SAME_PAIRS, MAJORITY, th, pilot=pilot), "P1 — FAIL class, answerable cases, invalid = error")

    # 3
    L += ["## 3. Pre-registered secondaries", ""]
    L += p1_lines(P.p1(ans, SAME_PAIRS, MAJORITY, th, invalid="exclude", pilot=pilot), "P1 — invalid answers excluded")
    ext = all(m in run1.verdicts for m in D.EXTENDED_MODELS)
    if ext:
        same_x, cross_x = extended_pair_sets()
        for inv, how in (("error", "invalid = error"), ("exclude", "invalid excluded")):
            L += p1_extended_lines(P.p1_extended(ans, same_x, cross_x, th, invalid=inv, pilot=pilot),
                                   f"P1-extended (PREREG §11 2026-12-15) — FAIL class, answerable cases, {how}")
    else:
        L += ["P1-extended (PREREG §11 2026-12-15): not computed — the added models are not in this dataset.", ""]

    # 4
    L += ["## 4. P2 and P3", ""]
    for inv, title in (("error", "P2 (primary: invalid = wrong vote)"), ("exclude", "P2 (secondary: invalid excluded; ties dropped)")):
        L += p2_lines(P.p2(pass_class_population(ans), MAJORITY, th, invalid=inv), title, th, pilot)
    for inv, title in (("error", "P3 (primary: invalid = error)"), ("exclude", "P3 (secondary: invalid excluded)")):
        L += p3_lines(P.p3(ans, MAJORITY, th, invalid=inv), title, pilot)
    if ext:
        for inv, how in (("error", "invalid = wrong vote"), ("exclude", "invalid excluded; ties dropped")):
            L += p2_lines(P.p2(pass_class_population(ans), MAJORITY7, th, invalid=inv),
                          f"P2, 7-model vote (pre-registered secondary, PREREG §11 2026-12-15), {how}", th, pilot)
        for inv, how in (("error", "invalid = error"), ("exclude", "invalid excluded")):
            L += p3_lines(P.p3(ans, MAJORITY7, th, invalid=inv),
                          f"P3, 7-model vote (pre-registered secondary, PREREG §11 2026-12-15), {how}", pilot)

    # 5
    L += ["## 5. Exploratory (not pre-registered predictions)", ""]
    no_ds = [m for m in MAJORITY if m != "deepseek-v4-flash"]
    L += p1_both(run1, MAJORITY, th, "Exploratory — P1 on all scorable cases (not only answerable; PREREG §7 lists "
                 "all-vs-answerable as exploratory)", pilot)
    L += p1_both(ans, no_ds, th, "Exploratory — P1 excluding deepseek-v4-flash (PREREG §11, 2026-11-26)", pilot)
    if not (run1.benchmark == "deepswe").any():    # PREREG s11 2026-12-17: the blocks would repeat the BFCL-only P2
        L += ["**Exploratory — P2 with DeepSWE PASS cases included (PREREG §11 2026-11-27)**: identical to the "
              "BFCL-only P2: no DeepSWE data loaded.", ""]
    else:
        for inv, how in (("error", "invalid = wrong vote"), ("exclude", "invalid excluded; ties dropped")):
            L += p2_lines(P.p2(ans, MAJORITY, th, invalid=inv), "Exploratory — P2 with DeepSWE PASS cases included "
                          f"(PREREG §11 2026-11-27: the P2 above uses BFCL PASS cases only), {how}", th, pilot,
                          pass_scope="PASS side BFCL + DeepSWE")

    L += per_model_lines(P.per_model(pass_class_population(ans), models, th))
    L += ["**Exploratory — pooled phi / kappa (both classes; DESIGN 7.4), answerable, invalid = error; PASS cases BFCL only**", "",
          "| pair | type | n | errors a/b | phi | kappa | findings CI |", "|---|---|---|---|---|---|---|"]
    pp = pass_class_population(ans)
    for a, b in itertools.combinations(models, 2):
        r = P.pooled_pair(pp, a, b, th)
        L.append(f"| {a} / {b} | {pair_kind(a, b)} | {r['n_cases']} | {r['errors_a']}/{r['errors_b']} | {f(r['phi'])} | "
                 f"{f(r['kappa'])} | {fci(r.get('ci_findings'), n=r['n_cases'], k=r['n_findings'])} |")
    L += [""]

    L += ["**Exploratory — every pair, FAIL class, answerable, invalid = error**", "",
          "| pair | type | n | errors a/b | phi | kappa | findings CI | case CI | shuffled null mean [band] | saturation |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for a, b in itertools.combinations(models, 2):
        L.append(pair_row(P.pair_result(ans, a, b, "fail", th), pair_kind(a, b)))
    L += [""]

    if cap32k_subs:
        d = ans
        for m, subs in cap32k_subs.items():
            d = d.with_substitutions(m, {c: v for c, v in subs.items() if c in d.case_ids})
        L += p1_both(d, MAJORITY, th, "Exploratory — P1 with the 32k re-run responses substituted for the capped ones", pilot)

    rans = rep2.subset(rep2.answerable)
    L += ["**Exploratory — test–retest (run 1 vs replicate 2, same model), FAIL class, answerable, invalid = error**", "",
          "Identical pairs: byte-identical non-empty responses / pairs answered in both runs, over every scorable case, no labels used "
          "(PREREG §11 2026-12-26). Where many pairs are identical, the retest phi overstates how repeatable the judgement is.", "",
          "| model | n | errors run1/run2 | retest phi | findings CI | identical pairs BFCL | identical pairs DeepSWE |",
          "|---|---|---|---|---|---|---|"]
    retest = {}
    same = lambda m: " | ".join("–" if not x or not x[1] else f"{x[0]}/{x[1]}" for x in
                                (D.identical_pairs(full1, full2, m, b) for b in ("bfcl", "deepswe")))
    f1, f2 = ans.subset(ans.labels == "fail"), rans.subset(rans.labels == "fail")
    assert f1.case_ids == f2.case_ids
    for m in models:
        e1, e2 = f1.errors(m), f2.errors(m)
        both = ~(np.isnan(e1) | np.isnan(e2))
        if m in RETEST_NOT_ESTIMABLE:
            retest[m] = math.nan
            L.append(f"| {m} | {int(both.sum())} | not estimable | not estimable | not estimable | {same(m)} |")
            continue
        retest[m] = core.phi(e1, e2)
        c = core.boot_ci(lambda idx: core.phi(e1[idx], e2[idx]), len(e1), f1.findings, th["n_boot"], th["seed"],
                         "findings", th.get("ci_method", "percentile")) if th["n_boot"] else None
        L.append(f"| {m} | {int(both.sum())} | {int(np.nansum(e1[both]))}/{int(np.nansum(e2[both]))} | {f(retest[m])} | "
                 f"{fci(c, 'phi', int(both.sum()), int(len(np.unique(f1.findings[both]))))} | {same(m)} |")
    L += [""] + [f"{m}: retest not estimable. Replicate 2 repeats replicate 1, so it carries no new information; this is not "
                 "perfect agreement (PREREG §11 2026-12-26)." for m in models if m in RETEST_NOT_ESTIMABLE]
    L += ["", "Same-family phi relative to the retest ceiling sqrt(r_a·r_b) (exploratory):", ""]
    for a, b in [p for p in extended_pair_sets()[0] + [EXPLORATORY_PAIR] if p[0] in models and p[1] in models]:
        ph = core.phi(f1.errors(a), f1.errors(b))
        if {a, b} & RETEST_NOT_ESTIMABLE:
            L.append(f"- {a} / {b}: phi {f(ph)}, ceiling not estimable, ratio not estimable")
            continue
        ceil = math.sqrt(retest[a] * retest[b]) if retest[a] > 0 and retest[b] > 0 else math.nan
        L.append(f"- {a} / {b}: phi {f(ph)}, ceiling {f(ceil)}, ratio {f(ph / ceil if math.isfinite(ceil) and ceil else math.nan)}")
    L += [""]

    L += ["**Exploratory — gemini / gemma pair (FAIL and PASS class)**", "",
          "| pair | class | n | errors a/b | phi | kappa | findings CI | case CI | shuffled null | saturation |", "|---|---|---|---|---|---|---|---|---|---|"]
    for cls in ("fail", "pass"):
        r = P.pair_result(pass_class_population(ans), *EXPLORATORY_PAIR, cls, th)
        L.append(pair_row(r, cls).replace(f"| {cls} |", f"| {cls} |", 1))
    L += [""]

    L += ["**Exploratory — PASS-class (false-fail) correlation, BFCL only**", ""]
    L += p1_both(pass_class_population(ans), MAJORITY, th, "PASS class, answerable, BFCL only", pilot, cls="pass")

    no_on = [m for m in MAJORITY if m not in ALWAYS_ON]
    dropped = ", ".join(m for m in MAJORITY if m in ALWAYS_ON)
    L += p1_both(ans, no_on, th, f"Exploratory — P1 without the always-on models ({dropped})", pilot)
    # DESIGN section 9: every primary and majority-vote result also without the always-on models
    for inv, how in (("error", "invalid = wrong vote"), ("exclude", "invalid excluded; ties dropped")):
        L += p2_lines(P.p2(pass_class_population(ans), no_on, th, invalid=inv),
                      f"Exploratory — P2 without the always-on models ({dropped}; majority of {len(no_on)}), {how}", th, pilot)
    for inv, how in (("error", "invalid = error"), ("exclude", "invalid excluded")):
        L += p3_lines(P.p3(ans, no_on, th, invalid=inv),
                      f"Exploratory — P3 without the always-on models ({dropped}), {how}", pilot)
    if not pilot:                                   # PREREG s11 2026-12-19: confirmatory stage only
        L += difficulty_lines(run1, th)
    if flagged:
        L += sensitivity_lines(full1, th, len(flagged), pilot, ext)
    if old_route:
        L += route_lines((full1, full2), old_route, flagged, th, pilot, ext)
    if ultra_fill is not None:
        L += ultra_fill_lines(ultra_fill, flagged, th, pilot)
    if not pilot:                                   # PREREG s11 2026-12-27: population BFCL + DeepSWE
        L += p1_sensitivity_lines(ans, rans, th, pilot, ext)
    return "\n".join(L) + "\n"


def disattenuated_lines(r, title):
    name = lambda p: f"{p[0]} / {p[1]}"
    nk = dict(n=r["n_cases"], k=r["n_findings"])
    n_kept = {k: len(v) for k, v in r["kept"].items()}
    out = [f"**{title}** — no category (sensitivity).", "",
           f"{r['class'].upper()} class: {r['n_cases']} cases, {r['n_findings']} findings. Pairs kept: {n_kept['same']} of {r['n_same']} "
           f"same-family, {n_kept['cross']} of {r['n_cross']} cross-family. Dropped, each under the first reason that applies:"]
    for why, text in (("saturation", "saturation rule"), ("marked", "retest marked not estimable (" + ", ".join(sorted(RETEST_NOT_ESTIMABLE)) + ")"),
                      ("ceiling", "retest phi undefined or not above 0")):
        by = {k: [name(p) for kind, p, w in r["dropped"] if kind == k and w == why] for k in ("same", "cross")}
        out.append(f"- {text}: {len(by['same'])} same-family ({', '.join(by['same']) or 'none'}); "
                   f"{len(by['cross'])} cross-family ({', '.join(by['cross']) or 'none'})")
    if not r["estimable"]:
        return out + ["", "Result: **not estimable** (no same-family or no cross-family pair left).", ""]
    out += ["", f"Difference in phi / ceiling (mean same − mean cross) = {f(r['difference'])}, findings-level 95% CI "
            f"{fci(r.get('ci_findings'), **nk)}; case-level CI {fci(r.get('ci_cases'), **nk)}. Ordinary phi difference on the same "
            f"pairs = {f(r['phi_difference'])}, findings-level 95% CI {fci(r.get('phi_ci_findings'), **nk)}; case-level CI "
            f"{fci(r.get('phi_ci_cases'), **nk)}.", "",
            "Cross pairs undefined in findings-level resamples (left out of that resample's cross mean): "
            + (", ".join(f"{name(p)} {v:.1%}" for p, v in (r.get("cross_undefined_share") or {}).items()) or "none") + ".", "",
            "| pair | type | phi | ceiling | phi / ceiling |", "|---|---|---|---|---|"]
    return out + [f"| {name(p['pair'])} | {p['kind']} | {f(p['phi'])} | {f(p['ceiling'])} | {f(p['ratio'])} |" for p in r["pairs"]] + [""]


def without_models(pairs, models):
    return [p for p in pairs if not set(p) & set(models)]


def p1_sensitivity_lines(ans, rans, th, pilot, ext):
    """PREREG s11 2026-12-27: (a) disattenuated P1, (b) P1 without the models known not to run at temperature 0."""
    L = ["## 9. Sensitivity: P1 and retest noise, P1 and temperature (PREREG §11 2026-12-27)", "",
         "Sections 2–4 decide. (a) divides each pair's phi by its retest ceiling sqrt(r_a·r_b); ratios are not capped at 1, and many "
         "identical replicate answers make a retest, and so a ceiling, too high. (b) drops " + ", ".join(sorted(NOT_TEMPERATURE_0))
         + "; the remaining models are those not known to ignore temperature 0, not models shown to honour it.", ""]
    sets = [("P1", SAME_PAIRS, list(itertools.combinations(MAJORITY, 2)), None)]
    if ext:
        sets.append(("P1-extended", *extended_pair_sets(), P.PAIRWISE_MODEL))
    hows = (("error", "invalid = error"), ("exclude", "invalid excluded"))
    for name, same, cross, pairwise in sets:
        for inv, how in hows:
            L += disattenuated_lines(P.p1_disattenuated(ans, rans, same, cross, th, inv, not_estimable=RETEST_NOT_ESTIMABLE,
                                                        pairwise=pairwise),
                                     f"Sensitivity (a), disattenuated — {name}, FAIL class, answerable cases, {how}")
    tag = "Sensitivity (b), without the models known not to run at temperature 0"
    L += p1_both(ans, [m for m in MAJORITY if m not in NOT_TEMPERATURE_0], th, f"{tag} — P1, FAIL class, answerable cases", pilot)
    if ext:
        same, cross = (without_models(x, NOT_TEMPERATURE_0) for x in extended_pair_sets())
        for inv, how in hows:
            L += p1_extended_lines(P.p1_extended(ans, same, cross, th, invalid=inv, pilot=pilot),
                                   f"{tag} — P1-extended, FAIL class, answerable cases, {how}")
    return L


def sensitivity_lines(full, th, n_flagged, pilot, ext):
    """PREREG s11 2026-12-24: the pre-registered analyses with the self-disclosing cases included."""
    ans = full.subset(full.answerable)
    tag = "Sensitivity (self-disclosing cases included)"
    L = ["## 6. Sensitivity: self-disclosing cases included (PREREG §11 2026-12-24)", "",
         f"Same analyses as sections 2–4 with the {n_flagged} flagged cases put back. Sections 2–4 decide; any verdict word below "
         "only shows whether the outcome depends on the exclusion. CI coverage was simulated for the primary population, "
         "not for this one.", ""]
    return L + prereg_repeat(ans, tag, th, pilot, ext)


def prereg_repeat(ans, tag, th, pilot, ext):
    """P1, P1-extended, P2 and P3 on another version of the answerable data, each titled with tag."""
    L = p1_both(ans, MAJORITY, th, f"{tag} — P1, FAIL class, answerable cases", pilot)
    votes = [("5-model vote", MAJORITY)]
    if ext:
        same_x, cross_x = extended_pair_sets()
        for inv, how in (("error", "invalid = error"), ("exclude", "invalid excluded")):
            L += p1_extended_lines(P.p1_extended(ans, same_x, cross_x, th, invalid=inv, pilot=pilot),
                                   f"{tag} — P1-extended, FAIL class, answerable cases, {how}")
        votes.append(("7-model vote", MAJORITY7))
    for name, vote in votes:
        for inv, how in (("error", "invalid = wrong vote"), ("exclude", "invalid excluded; ties dropped")):
            L += p2_lines(P.p2(pass_class_population(ans), vote, th, invalid=inv), f"{tag} — P2, {name}, {how}", th, pilot)
        for inv, how in (("error", "invalid = error"), ("exclude", "invalid excluded")):
            L += p3_lines(P.p3(ans, vote, th, invalid=inv), f"{tag} — P3, {name}, {how}", pilot)
    return L


def difficulty_lines(run1, th, n_boot=None):
    """PREREG s11 2026-12-19: exploratory difficulty-adjusted co-error analysis, (a) and (b)."""
    title = ("**Exploratory — difficulty-adjusted co-error (PREREG §11 2026-12-19; no verdict), FAIL class, answerable, "
             "BFCL + DeepSWE, invalid = error, P1-extended pairs**")
    same, cross = extended_pair_sets()
    models = list(model_families())
    if not set(models) <= set(run1.verdicts):
        return [title + ": not computed: " + ", ".join(sorted(set(models) - set(run1.verdicts))) + " not loaded.", ""]
    if n_boot is None:                              # the s11 resample count; n_boot 0 (no CIs) as for every analysis
        n_boot = DF.N_BOOT if th.get("n_boot") else 0
    r = DF.difficulty_adjusted(run1, same, cross, models, th, n_boot=n_boot)
    g, ga = r["glmm"], r["glmm_rate_adjusted"]
    nk = dict(n=r["n_cases"], k=r["n_findings"])
    L = [title, "", f"Headline (PREREG §11 2026-12-20): rate-adjusted Mantel–Haenszel risk difference (same − cross), "
         f"within strata of difficulty × expected co-error = {f(r['mh_difference_rate_adjusted'])}, findings-level 95% CI "
         f"{fci(r.get('ci_mh_difference_rate_adjusted'), **nk)} (details in (b, rate-adjusted) below). On synthetic data "
         "with no family effect its CI covered 0 in 18 of 20 seeds, mean |MH| 0.0061.", "",
         f"{r['n_cases']} cases, {r['n_findings']} findings; {r['n_rows']} (pair, case) rows over "
         f"{r['n_same_pairs']} same-family and {r['n_cross_pairs']} cross-family pairs.", "",
         f"(a) Mixed-effects logistic regression co_error ~ same_family_pair + (1 | case): b1 (log odds ratio, same vs "
         f"cross) = {f(g['b1'])} (odds ratio {f(r['odds_ratio'])}), findings-level 95% CI {fci(r.get('ci_b1'), **nk)}; "
         f"b0 = {f(g['b0'])}; case random-intercept SD s = {f(g['s'])}. Rows of one case are treated as independent given "
         "the case intercept although pairs share models; each model's own error rate is not adjusted for.", "",
         f"(a, rate-adjusted, secondary; PREREG §11 2026-12-19 and 2026-12-20) adding the larger and the smaller of the "
         f"two models' logit error rates (on all analysed cases) as covariates: b1 = {f(ga['b1'])} (odds ratio "
         f"{f(r['odds_ratio_rate_adjusted'])}), findings-level 95% CI {fci(r.get('ci_b1_rate_adjusted'), **nk)}; "
         f"b0 = {f(ga['b0'])}, larger-rate coefficient = {f(ga['b_hi'])}, smaller-rate coefficient = {f(ga['b_lo'])}, "
         f"s = {f(ga['s'])}. Measured null bias on synthetic data (20 seeds, a high-error same-family pair, no family "
         f"effect): " + f"mean b1 {RATE_ADJUSTED_B1_NULL_BIAS[0]:.2f} (range {RATE_ADJUSTED_B1_NULL_BIAS[1]:.2f} to {RATE_ADJUSTED_B1_NULL_BIAS[2]:.2f})" + ". The rates are computed once on the analysed cases (not re-estimated per resample).", "",
         f"(b) Co-error rate within case-difficulty strata (difficulty = number of the other {len(models) - 2} models "
         f"erring on the case): Mantel–Haenszel risk difference (same − cross) = {f(r['mh_difference'])}, "
         f"findings-level 95% CI {fci(r.get('ci_mh_difference'), **nk)}.", "",
         "| stratum (other models erring) | rows | cases | same-family rows | same co-error rate | cross-family rows | "
         "cross co-error rate | difference |", "|---|---|---|---|---|---|---|---|"]
    for s in r["strata"]:
        L.append(f"| {s['stratum']} | {s['rows']} | {s['cases']} | {s['same_rows']} | {f(s['same_rate'])} | "
                 f"{s['cross_rows']} | {f(s['cross_rate'])} | {f(s['difference'])} |")
    shown = [s for s in r["strata_joint"] if s["rows"]]
    L += ["", f"(b, rate-adjusted, headline; PREREG §11 2026-12-19 and 2026-12-20) within strata of difficulty × the pair's expected "
          "co-error under independence (product of the two models' error rates on all analysed cases; bins "
          + ", ".join(DF.expected_label(i) for i in range(len(DF.EXPECTED_BINS))) + "): Mantel–Haenszel risk difference "
          f"(same − cross) = {f(r['mh_difference_rate_adjusted'])}, findings-level 95% CI "
          f"{fci(r.get('ci_mh_difference_rate_adjusted'), **nk)}. {len(shown)} of {len(r['strata_joint'])} strata hold "
          "rows (the others are omitted below); only strata with both kinds of rows enter the summary.", "",
          "| difficulty | expected co-error | rows | cases | same-family rows | same co-error rate | cross-family rows | "
          "cross co-error rate | difference |", "|---|---|---|---|---|---|---|---|---|"]
    for s in shown:
        L.append(f"| {s['stratum'][0]} | {s['stratum'][1]} | {s['rows']} | {s['cases']} | {s['same_rows']} | "
                 f"{f(s['same_rate'])} | {s['cross_rows']} | {f(s['cross_rate'])} | {f(s['difference'])} |")
    return L + [""]


def route_lines(new, old, flagged, th, pilot, ext):
    """PREREG s11 2026-12-24 (routes): sensitivity with old-route BFCL verdicts, and old-vs-new-route agreement."""
    d = old[0].subset(~np.isin(old[0].case_ids, flagged))
    assert old[0].case_ids == new[0].case_ids and old[1].case_ids == new[1].case_ids
    names = ", ".join(D.REROUTED_MODELS)
    L = ["## 7. Routes (PREREG §11 2026-12-24)", "",
         f"Sections 2–5 use the new-route responses of {names} on both benchmarks. Below, their BFCL verdicts come from the "
         "old routes instead (DeepSWE exists on the new routes only). Sections 2–4 decide.", ""]
    L += prereg_repeat(d.subset(d.answerable), "Sensitivity (old-route BFCL)", th, pilot, ext)
    L += ["**Exploratory — old vs new route on BFCL, all scorable cases (verdicts pass / fail / invalid; no labels used)**", "",
          "The same-route rows (run 1 vs replicate 2) show how much a model disagrees with itself without a route change.", "",
          "| model | comparison | n | agreement | kappa |", "|---|---|---|---|---|"]
    for m in D.REROUTED_MODELS:
        for how, x, y in (("old vs new route, run 1", old[0], new[0]), ("old vs new route, replicate 2", old[1], new[1]),
                          ("old route, run 1 vs replicate 2", old[0], old[1]), ("new route, run 1 vs replicate 2", new[0], new[1])):
            b = x.benchmark == "bfcl"
            n, agree, kap = verdict_agreement(x.verdicts[m][b], y.verdicts[m][b])
            L.append(f"| {m} | {how} | {n} | {f(agree)} | {f(kap)} |")
    return L + [""]


def verdict_agreement(x, y):
    """(n, share equal, Cohen's kappa) over cases answered in both; kappa nan if chance agreement is 1."""
    p = [(a, b) for a, b in zip(x, y) if a is not None and b is not None]
    if not p:
        return 0, math.nan, math.nan
    n = len(p)
    po = sum(a == b for a, b in p) / n
    ca, cb = collections.Counter(a for a, _ in p), collections.Counter(b for _, b in p)
    pe = sum(ca[k] * cb[k] for k in ca) / n ** 2
    return n, po, (po - pe) / (1 - pe) if pe < 1 else math.nan


def ultra_fill_lines(filled, flagged, th, pilot):
    """PREREG s11 2026-12-25: P1-extended and nemotron-3-ultra's pairs with its missing cases filled from OpenRouter, run 1."""
    d = filled.subset(~np.isin(filled.case_ids, flagged))
    ans, m = d.subset(d.answerable), P.PAIRWISE_MODEL
    n = len(filled.meta.get("ultra_filled") or [])
    k = int(np.isin(ans.case_ids, filled.meta.get("ultra_filled") or []).sum())
    tag = f"Sensitivity ({m} filled from OpenRouter)"
    L = [f"## 8. Sensitivity: {m}'s missing cases filled (PREREG §11 2026-12-25)", "",
         f"Run 1 only. {n} DeepSWE cases without an accepted response on the primary route take {m}'s verdict from OpenRouter "
         f"(Fireworks standard tier; served precision unconfirmed on both routes); {k} of them are answerable and not "
         "self-disclosing. Sections 2–4 decide.", ""]
    same_x, cross_x = extended_pair_sets()
    for inv, how in (("error", "invalid = error"), ("exclude", "invalid excluded")):
        L += p1_extended_lines(P.p1_extended(ans, same_x, cross_x, th, invalid=inv, pilot=pilot),
                               f"{tag} — P1-extended, FAIL class, answerable cases, {how}")
    L += [f"**{tag} — every pair with {m}, FAIL class, answerable, invalid = error**", "",
          "| pair | type | n | errors a/b | phi | kappa | findings CI | case CI | shuffled null mean [band] | saturation |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    return L + [pair_row(P.pair_result(ans, m, b, "fail", th), pair_kind(m, b)) for b in d.verdicts if b != m] + [""]


def synthetic_inputs(seed=0):
    from analysis import synthetic as S
    planted = {SAME_PAIRS[0]: {"fail": 0.5}}
    models = D.ORIGINAL_MODELS + D.EXTENDED_MODELS        # all 14 models, so the s11 2026-12-15 sections are built
    r1 = S.make(n_findings=16, cases_per_finding=3, fail_share=0.6, planted=planted, invalid_share=0.2, seed=seed,
                answerable_share=0.8, models=models)
    r2 = S.make(planted=planted, invalid_share=0.2, seed=seed + 1, base=r1, models=models)   # same cases, fresh errors
    capped = {"glm-5.2": {r1.case_ids[i]: "fail" for i, x in enumerate(r1.verdicts["glm-5.2"]) if x == "invalid"}}
    for d in (r1, r2):           # stands in for the BFCL pilot, so its PASS class is analysed as BFCL's is
        d.benchmark[:] = "bfcl"
    return r1, r2, capped


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--synthetic", action="store_true")
    g.add_argument("--real", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--benchmarks", default="bfcl", help="--real: comma-separated benchmarks to load (bfcl,deepswe)")
    a = ap.parse_args()
    th = json.load(open(os.path.join(ROOT, "analysis", "thresholds.json")))
    if a.synthetic:
        r1, r2, capped = synthetic_inputs()
        th = {**th, "saturation_min_errors": th["saturation_min_errors"] or 5, "n_boot": th["n_boot"] or 500,
              "p1_refute_point_threshold": th["p1_refute_point_threshold"] or 0.05,
              "p2_max_fraction_of_independent_gain": th["p2_max_fraction_of_independent_gain"] or 0.5,
              "p3_min_margin": th["p3_min_margin"] or 0.10, "n_boot": 500, "_note": "SYNTHETIC demo: n_boot lowered to 500 for speed"}
        out = a.out or os.path.join(ROOT, "results", "analysis_report_SYNTHETIC.md")
        text = "> **SYNTHETIC DATA — planted answer: glm-5.2/glm-5.3-flash FAIL-class phi = 0.5, all else independent.**\n\n" + build(r1, r2, th, capped)
    else:
        bms = tuple(b.strip() for b in a.benchmarks.split(",") if b.strip())
        r1 = D.load_real(bms, extended=True)
        r2 = D.load_real(bms, raw=os.path.join(ROOT, "results", "raw_rep2.jsonl"), replicate=2, extended=True)
        capfile = os.path.join(ROOT, "results", "raw_cap32k.jsonl")
        old = fill = None
        if "deepswe" in bms:                         # PREREG s11 2026-12-24: old-route BFCL as sensitivity
            old = tuple(D.load_real(bms, raw=r, replicate=k, extended=True, bfcl_route="old") for k, r in
                        ((1, None), (2, os.path.join(ROOT, "results", "raw_rep2.jsonl"))))
            fill = D.load_real(bms, extended=True, ultra_fill=True)      # PREREG s11 2026-12-25
        c32 = D.load_real(("bfcl",), raw=capfile, max_tokens=32768, models=["glm-5.2", "glm-5.3-flash", "qwen3.5-397b"])
        capped = {m: {c: v for c, v in zip(c32.case_ids, c32.verdicts[m]) if v is not None} for m in c32.verdicts}
        out = a.out or os.path.join(ROOT, "results", "analysis_report.md")
        text = build(r1, r2, th, capped, pilot=stage(r1) == "pilot", old_route=old, ultra_fill=fill)      # PREREG s11 2026-12-19, confirmatory path
    open(out, "w").write(text)
    print(out)


if __name__ == "__main__":
    main()
