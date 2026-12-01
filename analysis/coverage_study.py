"""Coverage of the findings-level bootstrap CIs for phi (percentile and BCa) on synthetic data (no model output).

Reports how often the nominal 95% CI contains the planted phi. The 'bfcl_real' configuration has BFCL's
answerable FAIL-class cluster structure, derived when the study runs from the frozen labels (data/cases.jsonl
and data/answerability_final.jsonl, hash-checked): one cluster per finding, of the size of that finding's
answerable FAIL cases (review-2 #3). Error rate per model 0.3 (an assumption; real rates are not used).
Usage: python3 -m analysis.coverage_study [reps]"""
import collections
import json
import os
import sys

import numpy as np

from analysis import core, data as D, synthetic as S

GLM = ("glm-5.2", "glm-5.3-flash")
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results", "analysis_coverage_synthetic.json")


def bfcl_fail_cluster_sizes():
    """Sorted answerable FAIL cases per finding in BFCL, from the frozen labels only (no responses)."""
    D.check_answerability_hash()
    ans = {r["case_id"]: r["final_label"] for r in map(json.loads, open(D.ANSWERABILITY))}
    n = collections.Counter(c["finding_slug"] for c in map(json.loads, open(os.path.join(D.ROOT, "data", "cases.jsonl")))
                            if c["benchmark"] == "bfcl" and c["scorable"] and c["label"] == "fail"
                            and ans.get(c["case_id"]) == "yes")
    return sorted(n.values())


def clustered(sizes, seed, planted):
    """FAIL-only synthetic data with one finding per entry of sizes, holding that many cases."""
    k = max(sizes)
    ds = S.make(n_findings=len(sizes), cases_per_finding=k, fail_share=1.0, planted={GLM: {"fail": planted}}, seed=seed)
    keep = np.zeros(len(sizes) * k, bool)
    for i, n in enumerate(sizes):
        keep[i * k: i * k + n] = True
    d = ds.subset(keep)
    assert sorted(collections.Counter(d.findings).values()) == sorted(sizes)
    return d


def configs():  # label, builder, cluster sizes (None: equal-size synthetic)
    sizes = bfcl_fail_cluster_sizes()
    return [
        ("bfcl_real", lambda s, p: clustered(sizes, s, p), sizes),
        ("40_findings", lambda s, p: S.make(n_findings=40, cases_per_finding=3, fail_share=0.6, planted={GLM: {"fail": p}}, seed=s), None),
        ("150_findings", lambda s, p: S.make(n_findings=150, cases_per_finding=3, fail_share=0.6, planted={GLM: {"fail": p}}, seed=s), None),
    ]


def run(reps=200, n_boot=500):
    """Percentile and BCa coverage from the same bootstrap resamples per dataset."""
    out = []
    for label, make, sizes in configs():
        for planted in (0.5, 0.0):
            stats = {m: {"cover": 0, "width": 0.0, "undefined": 0} for m in ("percentile", "bca")}
            nf = nc = 0
            for s in range(reps):
                ds = make(10_000 + s, planted)
                f = ds.subset(ds.labels == "fail")
                nf, nc = len(np.unique(f.findings)), len(f.case_ids)
                ea, eb = f.errors(GLM[0]), f.errors(GLM[1])
                stat = lambda idx: core.phi(ea[idx], eb[idx])
                vals = core.bootstrap(stat, len(ea), f.findings, n_boot, s, "findings")
                cis = {"percentile": core.ci(vals),
                       "bca": core.ci_bca(vals, stat(np.arange(len(ea))), core.jackknife(stat, len(ea), f.findings))}
                for m, c in cis.items():
                    if not (np.isfinite(c["lo"]) and np.isfinite(c["hi"])):
                        stats[m]["undefined"] += 1; continue
                    stats[m]["cover"] += c["lo"] <= planted <= c["hi"]; stats[m]["width"] += c["hi"] - c["lo"]
            for m, st in stats.items():
                n_ok = reps - st["undefined"]
                out.append({"label": label, "method": m, "n_findings": nf, "fail_cases": nc, "planted_phi": planted,
                            "cluster_sizes": sizes, "reps": reps, "n_boot": n_boot, "error_rate_assumed": 0.3,
                            "coverage": round(st["cover"] / n_ok, 3) if n_ok else None,
                            "mean_ci_width": round(st["width"] / n_ok, 3) if n_ok else None,
                            "reps_ci_undefined": st["undefined"]})
                print(out[-1], flush=True)
    return out


if __name__ == "__main__":
    res = run(int(sys.argv[1]) if len(sys.argv) > 1 else 200)
    json.dump(res, open(OUT, "w"), indent=1)
