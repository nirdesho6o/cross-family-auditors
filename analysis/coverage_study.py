"""Coverage of the findings-level percentile bootstrap CI for phi on synthetic data (no real data).

Reports how often the nominal 95% CI contains the planted phi. The 'bfcl_real' configuration matches
BFCL's answerable FAIL class exactly: 19 cases from 11 findings (8 findings with 2 cases, 3 with 1),
taken from the frozen answerability labels' counts, not from any model output. Error rate per model 0.3
(an assumption; real rates are not used). Usage: python3 -m analysis.coverage_study [reps]"""
import json
import os
import sys

import numpy as np

from analysis import prereg as P, synthetic as S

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
    out = []
    for label, make in CONFIGS:
        for planted in (0.5, 0.0):
            cover = undefined = width = 0
            nf = nc = 0
            for s in range(reps):
                ds = make(10_000 + s, planted)
                f = ds.subset(ds.labels == "fail")
                nf, nc = len(np.unique(f.findings)), len(f.case_ids)
                r = P.pair_result(ds, *GLM, "fail", {"saturation_min_errors": 5, "n_boot": n_boot, "seed": s}, null=False)
                c = r["ci_findings"]
                if c["n_defined"] == 0:
                    undefined += 1; continue
                cover += c["lo"] <= planted <= c["hi"]; width += c["hi"] - c["lo"]
            n_ok = reps - undefined
            out.append({"label": label, "n_findings": nf, "fail_cases": nc, "planted_phi": planted, "reps": reps,
                        "error_rate_assumed": 0.3, "coverage": round(cover / n_ok, 3) if n_ok else None,
                        "mean_ci_width": round(width / n_ok, 3) if n_ok else None, "reps_all_undefined": undefined})
            print(out[-1], flush=True)
    return out


if __name__ == "__main__":
    res = run(int(sys.argv[1]) if len(sys.argv) > 1 else 200)
    json.dump(res, open(OUT, "w"), indent=1)
