#!/usr/bin/env python3
"""Run the OpenRouter models in the order of PREREG s11 2026-12-25, one request at a time, stopping cleanly when the key's
credit is below auditors.run.CREDIT_FLOOR_USD (checked before each call by the runner). Finished cases are never called
again, so the same command resumes after a top-up. DeepSWE progress comes from the key files only (blind).

Usage: scripts/openrouter_queue.py [--status]
"""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from auditors import run as R  # noqa: E402
from auditors.prompt import prompt_hash, render  # noqa: E402

STEPS = [("mistral-small-2603", "deepswe", 1), ("mistral-small-2603", "deepswe", 2),
         ("nemotron-3-ultra", "deepswe", 1), ("nemotron-3-ultra", "deepswe", 2),
         ("nemotron-3-ultra", "bfcl", 1), ("nemotron-3-ultra", "bfcl", 2)]
PASSES = 3                                       # a case whose attempts all failed is tried again in a later pass


def left(model, bench, rep, cfg):
    cases, sh = R.select_cases(bench), R.settings_hash(cfg[model])
    done = R.done_keys(R.default_raw(True, bench, rep))
    return sum((model, c["case_id"], prompt_hash(render(c)), sh, rep) not in done for c in cases), len(cases)


def log(*a):
    print(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), *a, flush=True)


def status(cfg):
    for model, bench, rep in STEPS:
        n, total = left(model, bench, rep, cfg)
        log(f"{model} {bench} replicate {rep}: {total - n}/{total} done, {n} left")
    log(f"credit left ${R.openrouter_credit():.4f}")


def main():
    R.load_dotenv()
    cfg = R.load_config(routes=R.ROUTES)
    if "--status" in sys.argv:
        return status(cfg)
    for model, bench, rep in STEPS:
        for _ in range(PASSES):
            if not left(model, bench, rep, cfg)[0]:
                break
            if R.openrouter_credit() < R.CREDIT_FLOOR_USD:
                log("credit below the floor: stopped")
                return status(cfg)
            log(f"start {model} {bench} replicate {rep}")
            r = subprocess.run([sys.executable, "-u", "-m", "auditors.run", "--models", model, "--benchmark", bench, "--routes",
                            "--replicate", str(rep)], cwd=ROOT)
            if r.returncode == R.EXIT_STOPPED:   # floor reached, or OpenRouter refused for lack of credit (402)
                log("stopped by credit: later steps are not started")
                return status(cfg)
            r.check_returncode()
    log("queue finished")
    status(cfg)


if __name__ == "__main__":
    main()
