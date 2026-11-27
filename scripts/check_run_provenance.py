"""Runner provenance check, from the records themselves (no model calls, no labels, no accuracy).

For every record in results/raw*.jsonl:
 (a) the stored request fields (model_id, max_tokens, temperature_sent, reasoning_mode +
     reasoning_request_params) are compared with PREREG §3 plus the §11 deviations;
 (b) for 'ok' records, the verdict is re-parsed from the stored response with the committed parser
     (auditors.prompt.parse, with the runner's finish_reason=length -> invalid rule) and compared
     with the stored verdict.

What the records store: the runner writes model_id, max_tokens and the reasoning fields from the same
config dict that builds the HTTP body (auditors/run.py openai_chat), and temperature_sent is the
value actually put in the body. The literal request body, the endpoint (base_url / provider) and the
request headers are NOT stored.

Usage: python3 scripts/check_run_provenance.py [--out results/provenance_check.json]
"""
import argparse
import collections
import datetime as dt
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from auditors.prompt import parse  # noqa: E402

# PREREG §3 model set, with the §3 Gemini rule applied (gemini-3.5-flash only after the deadline).
PREREG_MODELS = {"glm-5.2", "glm-5.3-flash", "qwen3.5-397b", "qwen3.8-27b", "deepseek-v4-flash",
                 "muse-spark-1.3", "gemini-3.8-flash", "gemini-3.5-flash", "gemma-4-31b-it"}
GEMINI_FALLBACK_FROM = dt.datetime(2026, 11, 25, 18, 29, tzinfo=dt.timezone.utc)  # 23:59 IST Nov 25
# §3: output cap 8,192; §11 2026-11-25 (c): the capped responses re-run at 32,768 in a separate file.
CAP = {"raw.jsonl": 8192, "raw_rep2.jsonl": 8192, "raw_cap32k.jsonl": 32768}
REPLICATE = {"raw.jsonl": 1, "raw_rep2.jsonl": 2, "raw_cap32k.jsonl": 1}


def param_mismatches(r, fname):
    out = []
    if r["model_id"] not in PREREG_MODELS:
        out.append("model_id not in PREREG §3")
    if r["model_id"] == "gemini-3.5-flash" and dt.datetime.fromisoformat(r["ts"]) < GEMINI_FALLBACK_FROM:
        out.append("gemini-3.5-flash used before the §3 fallback deadline")
    if r["max_tokens"] != CAP[fname]:
        out.append(f"max_tokens {r['max_tokens']} != {CAP[fname]}")
    if r.get("replicate", 1) != REPLICATE[fname]:
        out.append(f"replicate {r.get('replicate', 1)} != {REPLICATE[fname]}")
    # §3: reasoning on wherever it can be switched on; models that can't toggle are recorded as such.
    mode, params = r.get("reasoning_mode"), r.get("reasoning_request_params")
    if mode == "on_via_params" and not params:
        out.append("reasoning switchable but no reasoning params sent")
    if mode not in ("on_via_params", "always_on"):
        out.append(f"reasoning_mode {mode!r}")
    if r["status"] == "ok":  # temperature_sent is written only once a request succeeded
        t, note = r.get("temperature_sent"), r.get("temperature_note")
        if not (t == 0 or (t is None and note)):
            out.append(f"temperature_sent {t!r} (note {note!r})")
    return out


def reparse(r):
    p = parse(r["response"])
    if r.get("finish_reason") == "length":
        p = "invalid"
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "results", "provenance_check.json"))
    a = ap.parse_args()
    report = {"checked_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
              "not_stored": ["literal request body", "endpoint / base_url (provider)", "request headers"],
              "files": {}}
    for path in sorted(glob.glob(os.path.join(ROOT, "results", "raw*.jsonl"))):
        fname = os.path.basename(path)
        recs = [json.loads(l) for l in open(path) if l.strip()]
        status = collections.Counter(r["status"] for r in recs)
        pm, vm = [], []
        for r in recs:
            m = param_mismatches(r, fname)
            if m:
                pm.append({"model": r["model"], "case_id": r["case_id"], "status": r["status"], "issues": m})
            if r["status"] == "ok":
                p = reparse(r)
                if p != r["parsed"]:
                    vm.append({"model": r["model"], "case_id": r["case_id"], "stored": r["parsed"], "reparsed": p})
        report["files"][fname] = {"records": len(recs), "status": dict(status),
                                  "param_mismatches": len(pm), "verdict_checked": status.get("ok", 0),
                                  "verdict_mismatches": len(vm), "param_detail": pm, "verdict_detail": vm}
        print(f"{fname}: {len(recs)} records {dict(status)}; param mismatches {len(pm)}; "
              f"verdicts re-parsed {status.get('ok', 0)}, mismatches {len(vm)}")
    json.dump(report, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
