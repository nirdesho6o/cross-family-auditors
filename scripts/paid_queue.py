#!/usr/bin/env python3
"""Run paid (model, benchmark, replicate) steps in the given order through auditors.run --routes. Stops at the first stop
for lack of credit (OpenRouter floor, or HTTP 402 from any provider) or for provider mismatches (3 calls), and starts no later step.
After a model's last step, each of its cases skipped for a mismatch is called once more. Finished cases are never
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
    """(cases without an answer, of them skipped for a mismatch, of these not yet re-attempted, cases)"""
    cases, sh = R.select_cases(bench), R.settings_hash(cfg[model])
    done = R.done_keys(R.default_raw(True, bench, rep))
    skipped = R.skipped_here(R.default_raw(True, bench, rep), model, sh, rep)
    return (sum((model, c["case_id"], prompt_hash(render(c)), sh, rep) not in done for c in cases), len(skipped),
            sum(n == 1 for n in skipped.values()), len(cases))


def log(*a):
    print(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), *a, flush=True)


def status(steps, cfg):
    for model, bench, rep in steps:
        n, skipped, _, total = left(model, bench, rep, cfg)
        log(f"{model} {bench} replicate {rep}: {total - n}/{total} done, {n} left ({skipped} skipped for a mismatch)")


def step(model, bench, rep, extra=()):
    """One runner process; True if it was stopped."""
    log(f"start {model} {bench} replicate {rep}", *extra)
    r = subprocess.run([sys.executable, "-u", "-m", "auditors.run", "--models", model, "--benchmark", bench, "--routes",
                        "--replicate", str(rep), *extra], cwd=ROOT)
    if r.returncode == R.EXIT_STOPPED:
        return True
    r.check_returncode()
    return False


def run_steps(steps, cfg):
    """False if a step was stopped."""
    for i, (model, bench, rep) in enumerate(steps):
        for _ in range(PASSES):
            n, skipped, _, _ = left(model, bench, rep, cfg)
            if n == skipped:
                break
            if step(model, bench, rep):
                return False
        if model not in [s[0] for s in steps[i + 1:]]:           # the model's last step: one re-attempt per skipped case
            for s in [s for s in steps if s[0] == model]:
                if left(*s, cfg)[2] and step(*s, ("--reattempt",)):
                    return False
    return True


def main(argv):
    cfg = R.load_config(routes=R.ROUTES)
    steps = [(m, b, int(r)) for m, b, r in (a.split(":") for a in argv if a != "--status")]
    if "--status" in argv:
        return status(steps, cfg)
    log("queue finished" if run_steps(steps, cfg) else
        "stopped by quota, credit or provider mismatches: later steps are not started")
    status(steps, cfg)


if __name__ == "__main__":
    main(sys.argv[1:])
