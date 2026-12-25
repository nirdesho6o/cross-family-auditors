#!/usr/bin/env python3
"""Run paid (model, benchmark, replicate) steps in the given order through auditors.run --routes. Stops at the first stop
for lack of credit (OpenRouter floor, or HTTP 402 from any provider) or for rate mismatches (3 cases), and starts no later step. Finished cases are never
called again, so the same command resumes. DeepSWE progress comes from the key files only (blind).

Usage: scripts/paid_queue.py [--status] nemotron-3-ultra:deepswe:1 nemotron-3-ultra:deepswe:2
"""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from auditors import run as R  # noqa: E402
from auditors.prompt import prompt_hash, render  # noqa: E402

PASSES = 3                                       # a case whose attempts all failed is tried again in a later pass


def left(model, bench, rep, cfg):
    cases, sh = R.select_cases(bench), R.settings_hash(cfg[model])
    done = R.done_keys(R.default_raw(True, bench, rep))
    return sum((model, c["case_id"], prompt_hash(render(c)), sh, rep) not in done for c in cases), len(cases)


def log(*a):
    print(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), *a, flush=True)


def status(steps, cfg):
    for model, bench, rep in steps:
        n, total = left(model, bench, rep, cfg)
        log(f"{model} {bench} replicate {rep}: {total - n}/{total} done, {n} left")


def main(argv):
    cfg = R.load_config(routes=R.ROUTES)
    steps = [(m, b, int(r)) for m, b, r in (a.split(":") for a in argv if a != "--status")]
    if "--status" in argv:
        return status(steps, cfg)
    for model, bench, rep in steps:
        for _ in range(PASSES):
            if not left(model, bench, rep, cfg)[0]:
                break
            log(f"start {model} {bench} replicate {rep}")
            r = subprocess.run([sys.executable, "-u", "-m", "auditors.run", "--models", model, "--benchmark", bench, "--routes",
                                "--replicate", str(rep)], cwd=ROOT)
            if r.returncode == R.EXIT_STOPPED:
                log("stopped by quota, credit or rate mismatches: later steps are not started")
                return status(steps, cfg)
            r.check_returncode()
    log("queue finished")
    status(steps, cfg)


if __name__ == "__main__":
    main(sys.argv[1:])
