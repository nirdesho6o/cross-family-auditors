"""Coverage of the findings-level percentile bootstrap CI for phi on synthetic data (no real data).

Reports how often the nominal 95% CI contains the planted phi. The 'bfcl_real' configuration matches
BFCL's answerable FAIL class exactly: 19 cases from 11 findings (8 findings with 2 cases, 3 with 1),
taken from the frozen answerability labels' counts, not from any model output. Error rate per model 0.3
(an assumption; real rates are not used). Usage: python3 -m analysis.coverage_study [reps]"""
import json
import os
import sys

import numpy as np

from analysis import core, synthetic as S

GLM = ("glm-5.2", "glm-5.3-flash")
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results", "analysis_coverage_synthetic.json")


def bfcl_real_size(seed, planted):
    """19 FAIL cases in 11 findings: 22 cases (11 x 2), then drop the second case of 3 findings."""
    ds = S.make(n_findings=11, cases_per_finding=2, fail_share=1.0, planted={GLM: {"fail": planted}}, seed=seed)
    keep = np.ones(22, bool); keep[[1, 3, 5]] = False
    d = ds.subset(keep)
    assert len(d.case_ids) == 19 and len(np.unique(d.findings)) == 11
    return d


CONFIGS = [  # label, builder
    ("bfcl_real", lambda s, p: bfcl_real_size(s, p)),
    ("40_findings", lambda s, p: S.make(n_findings=40, cases_per_finding=3, fail_share=0.6, planted={GLM: {"fail": p}}, seed=s)),
    ("150_findings", lambda s, p: S.make(n_findings=150, cases_per_finding=3, fail_share=0.6, planted={GLM: {"fail": p}}, seed=s)),
]


def run(reps=200, n_boot=500):
    """Percentile and BCa coverage from the same bootstrap resamples per dataset."""
    out = []
    for label, make in CONFIGS:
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
                            "reps": reps, "n_boot": n_boot, "error_rate_assumed": 0.3,
                            "coverage": round(st["cover"] / n_ok, 3) if n_ok else None,
                            "mean_ci_width": round(st["width"] / n_ok, 3) if n_ok else None,
                            "reps_ci_undefined": st["undefined"]})
                print(out[-1], flush=True)
    return out


if __name__ == "__main__":
    res = run(int(sys.argv[1]) if len(sys.argv) > 1 else 200)
    json.dump(res, open(OUT, "w"), indent=1)
