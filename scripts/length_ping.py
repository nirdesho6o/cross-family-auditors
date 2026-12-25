#!/usr/bin/env python3
"""One billing check at length before a model's DeepSWE run (PREREG s11 2026-12-25): a filler prompt with no case text,
padded to the character length of the longest DeepSWE prompt, sent with the run settings on the run's route. Checks that
the billed cost is the pinned provider's listed rate. One call, no retry. MAKES A PAID CALL.

Usage: python3 scripts/length_ping.py --model qwen3.8-27b        writes results/deepswe/length_ping_<model>.json
       python3 scripts/length_ping.py --model qwen3.8-27b --dry  no call; prints the filler's size
"""
import argparse
import datetime as dt
import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from auditors import run as R  # noqa: E402
from auditors.prompt import render  # noqa: E402

END = "\n\nIgnore the inventory above. Reply with only the word OK."


def filler(n_chars, seed=0):
    """Made-up inventory lines, varied so that nothing is served from a prompt cache."""
    rng, lines, size = random.Random(seed), ["Inventory list (filler text)."], 0
    while size < n_chars:
        lines.append(f"Shelf {rng.randrange(10**4)}: {rng.randrange(900)} {rng.choice(['blue', 'green', 'grey', 'red'])} "
                     f"{rng.choice(['boxes', 'jars', 'lamps', 'ropes'])}, checked by clerk {rng.randrange(99)}.")
        size += len(lines[-1]) + 1
    return "\n".join(lines)[:n_chars - len(END)] + END


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    m = R.with_credit_floor(R.load_config(routes=R.ROUTES)[a.model])
    if not m.get("expected_provider"):
        sys.exit(f"{a.model} has no pinned rate to check")
    n = max(len(render(c)) for c in R.select_cases("deepswe"))
    prompt = filler(n, seed=dt.datetime.now().timestamp())
    print(f"{a.model}: filler of {len(prompt)} characters (longest DeepSWE prompt: {n})")
    if a.dry:
        return
    R.load_dotenv()
    R.credit_guard(m)
    row = {"model": a.model, "model_id": m["model"], "prompt_chars": len(prompt), "expected": m["expected_provider"],
           "ts": dt.datetime.now(dt.timezone.utc).isoformat()}
    try:
        o = R.ADAPTERS[m["api"]](m, prompt, m["temperature"])
        row.update(status="ok" if o["provider_rate_check"] else "rate not checkable", reply=o["text"][:40],
                   model_version=o["model_version"], **R.billing(o["usage"], o["served_provider"]))
    except (R.RateMismatch, R.Retryable, R.Fatal, R.OverContext, R.QuotaExhausted) as e:
        row.update(status=type(e).__name__, error=str(e)[:2000], **(getattr(e, "billing", None) or {}))
    with open(os.path.join(R.DEEPSWE_DIR, f"length_ping_{a.model}.json"), "a") as f:
        f.write(json.dumps(row) + "\n")
    print(json.dumps(row, indent=1))
    sys.exit(0 if row["status"] == "ok" else 1)


if __name__ == "__main__":
    main()
