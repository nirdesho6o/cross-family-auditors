#!/usr/bin/env python3
"""Run one model over the 71 DeepSWE cases, replicate 1 then 2, resuming after each daily quota reset
(PREREG s11 2026-12-24). Written for the Gemini API free tier: gemini-3.5-flash (20 requests/day; reset ~08:00 UTC)
and gemma-4-31b-it (65 s spacing, set in config/routes_2026-12-24.json).

Blind: progress comes from results/deepswe/keys_*.jsonl only (status and time; no response, no verdict). Responses are
never opened here. Suspend-proof like scripts/gemini_daily.sh: it holds a systemd sleep inhibitor and polls the clock
instead of sleeping long. After a daily-quota stop the next attempt is 08:10 UTC; after other errors, 30 minutes.
One instance per model (flock).

Usage: scripts/deepswe_daily.py --model gemini-3.5-flash [--deadline-days 14]
       scripts/deepswe_daily.py --status
"""
import argparse
import collections
import datetime as dt
import fcntl
import os
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from auditors import run as R  # noqa: E402
from auditors.prompt import prompt_hash, render  # noqa: E402

UTC = dt.timezone.utc
MODELS = ("gemini-3.5-flash", "gemma-4-31b-it")
REPLICATES = (1, 2)


def raw_path(rep):
    return R.default_raw(True, "deepswe", rep)


def left(model, rep, cases, cfg):
    done, sh = R.done_keys(raw_path(rep)), R.settings_hash(cfg[model])
    return sum((model, c["case_id"], prompt_hash(render(c)), sh, rep) not in done for c in cases)


def last_reset(now):
    r = now.replace(hour=8, minute=0, second=0, microsecond=0)
    return r if now >= r else r - dt.timedelta(days=1)


def next_attempt_after_quota(now):
    return last_reset(now) + dt.timedelta(days=1, minutes=10)


def quota_stopped_since(model, since):
    """True if the model's newest key record (either replicate) is a daily-quota stop at or after `since`."""
    recs = [r for rep in REPLICATES for r in R.load_keys(raw_path(rep)) if r["model"] == model]
    last = max(recs, key=lambda r: r["ts"], default=None)
    return bool(last) and last["status"] == "quota_exhausted" and dt.datetime.fromisoformat(last["ts"]) >= since


def log(*a):
    print(dt.datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), *a, flush=True)


def attempt(model, cases, cfg, call=subprocess.run):
    """One pass over whatever is unfinished. Returns 'done', 'quota' or 'errors'."""
    start = dt.datetime.now(UTC)
    for rep in REPLICATES:
        if left(model, rep, cases, cfg):
            with open(os.path.join(R.DEEPSWE_DIR, f"run_{model}.log"), "a") as out:
                call([sys.executable, "-u", "-m", "auditors.run", "--models", model, "--benchmark", "deepswe", "--routes",
                      "--replicate", str(rep)], cwd=ROOT, stdout=out, stderr=subprocess.STDOUT)
            log(f"{model} replicate {rep}: {len(cases) - left(model, rep, cases, cfg)}/{len(cases)} done")
            if quota_stopped_since(model, start):
                return "quota"
    return "errors" if any(left(model, rep, cases, cfg) for rep in REPLICATES) else "done"


def status():
    cases, cfg = R.select_cases("deepswe"), R.load_config(routes=R.ROUTES)
    for rep in REPLICATES:
        recs = R.load_keys(raw_path(rep))
        for m in sorted({r["model"] for r in recs}):
            mine = [r for r in recs if r["model"] == m]
            print(f"{m} replicate {rep}: {len(cases) - left(m, rep, cases, cfg)}/{len(cases)} done; records "
                  f"{dict(collections.Counter(r['status'] for r in mine))}; first {min(r['ts'] for r in mine)[:19]}, "
                  f"last {max(r['ts'] for r in mine)[:19]} UTC")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=MODELS)
    ap.add_argument("--deadline-days", type=float, default=14)
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args()
    if a.status:
        return status()
    if not a.model:
        ap.error("--model or --status")
    if not os.environ.get("DEEPSWE_DAILY_INHIBITED") and shutil.which("systemd-inhibit"):
        os.environ["DEEPSWE_DAILY_INHIBITED"] = "1"
        os.execvp("systemd-inhibit", ["systemd-inhibit", "--what=sleep", "--mode=block", "--who=deepswe_daily.py",
                                      f"--why={a.model} DeepSWE daily resume", sys.executable, os.path.abspath(__file__), *sys.argv[1:]])
    os.makedirs(R.DEEPSWE_DIR, exist_ok=True)
    lock = open(os.path.join(R.DEEPSWE_DIR, f".daily_{a.model}.lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit(f"another deepswe_daily.py runs for {a.model}")
    cases, cfg = R.select_cases("deepswe"), R.load_config(routes=R.ROUTES)
    now = dt.datetime.now(UTC)
    deadline = now + dt.timedelta(days=a.deadline_days)
    target = next_attempt_after_quota(now) if quota_stopped_since(a.model, last_reset(now)) else now
    log(f"{a.model}: driver start (pid {os.getpid()}), first attempt {target:%Y-%m-%dT%H:%MZ}")
    while True:
        now = dt.datetime.now(UTC)
        if now >= deadline:
            sys.exit("deadline reached without finishing")
        if now >= target:
            r = attempt(a.model, cases, cfg)
            if r == "done":
                return log(f"{a.model}: both replicates complete")
            now = dt.datetime.now(UTC)
            target = next_attempt_after_quota(now) if r == "quota" else now + dt.timedelta(minutes=30)
            log(f"{a.model}: stopped ({r}); next attempt {target:%Y-%m-%dT%H:%MZ}")
        time.sleep(60)


if __name__ == "__main__":
    main()
