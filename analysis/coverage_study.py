"""Coverage of the findings-level percentile bootstrap CI for phi on synthetic data (no real data).
Reports how often the 95% CI contains the planted phi, by dataset size. Usage:
  python3 -m analysis.coverage_study [reps]"""
import json
import sys

from analysis import prereg as P, synthetic as S

GLM = ("glm-5.2", "glm-5.3-flash")


def run(reps=200, n_boot=500):
    out = []
    for nf, k, fs in [(16, 2, 0.75), (40, 3, 0.6), (150, 3, 0.6)]:
        for planted in (0.5, 0.0):
            cover = undefined = width = 0
            for s in range(reps):
                ds = S.make(n_findings=nf, cases_per_finding=k, fail_share=fs, planted={GLM: {"fail": planted}}, seed=10_000 + s)
                r = P.pair_result(ds, *GLM, "fail", {"saturation_min_errors": 5, "n_boot": n_boot, "seed": s}, null=False)
                c = r["ci_findings"]
                if c["n_defined"] == 0:
                    undefined += 1; continue
                cover += c["lo"] <= planted <= c["hi"]; width += c["hi"] - c["lo"]
            n_ok = reps - undefined
            out.append({"n_findings": nf, "approx_fail_cases": round(nf * k * fs), "planted_phi": planted, "reps": reps,
                        "coverage": round(cover / n_ok, 3) if n_ok else None, "mean_ci_width": round(width / n_ok, 3) if n_ok else None,
                        "reps_all_undefined": undefined})
            print(out[-1], flush=True)
    return out


if __name__ == "__main__":
    res = run(int(sys.argv[1]) if len(sys.argv) > 1 else 200)
    json.dump(res, open("results/analysis_coverage_synthetic.json", "w"), indent=1)
