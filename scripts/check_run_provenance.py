"""Runner provenance check, from the records themselves (no model calls, no labels, no accuracy).

For every record in results/raw*.jsonl:
 (a) the stored request fields (model_id, max_tokens, temperature_sent, reasoning_mode +
     reasoning_request_params) are compared with PREREG §3 plus the §11 deviations, and with
     config/models.json, independently of the record's own fields (review-2 #9): the record's model slot
     must map to its model_id; its reasoning mode and params must equal the slot's; every slot whose
     reasoning can be switched on (config mode on_via_params) must have sent params; and no params may
     turn reasoning off ('none', 'off', 'disabled', false, 0). Temperature: 0, or none sent with a
     temperature_note (the provider rejected it; PREREG §3 "where supported");
 (b) for 'ok' records, the verdict is re-parsed from the stored response with the committed parser
     (auditors.prompt.parse, with the runner's finish_reason=length -> invalid rule) and compared
     with the stored verdict.

What the records store: the runner writes model_id, max_tokens and the reasoning fields from the same
config dict that builds the HTTP body (auditors/run.py openai_chat), and temperature_sent is the
value actually put in the body. The literal request body, the endpoint (base_url / provider) and the
request headers are NOT stored.

With --dir results/extended (PREREG s11 2026-12-15): the six added models' records. There, only the s11 model IDs
and slots are allowed (and they are refused in results/), and every ok record of a provider-pinned slot (config
expected_provider) must name the pinned provider in served_provider and have provider_rate_check True.

Usage: python3 scripts/check_run_provenance.py [--dir results|results/extended] [--out PATH]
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
from auditors.run import load_config, refuse_unfrozen  # noqa: E402

# Independent of the records (review-2 #9): per model slot, the model ID and reasoning settings from
# config/models.json, and the slots whose reasoning can be switched on (mode on_via_params).
CONFIG = load_config()
SWITCHABLE = sorted(n for n, m in CONFIG.items() if (m.get("reasoning") or {}).get("mode") == "on_via_params")
OFF_VALUES = {"none", "off", "disabled", "disable", "false", "0", "no"}

# PREREG §3 model set, with the §3 Gemini rule applied (gemini-3.5-flash only after the deadline).
PREREG_MODELS = {"glm-5.2", "glm-5.3-flash", "qwen3.5-397b", "qwen3.8-27b", "deepseek-v4-flash",
                 "muse-spark-1.3", "gemini-3.8-flash", "gemini-3.5-flash", "gemma-4-31b-it"}
GEMINI_FALLBACK_FROM = dt.datetime(2026, 11, 25, 18, 29, tzinfo=dt.timezone.utc)  # 23:59 IST Nov 25
# §3: output cap 8,192; §11 2026-11-25 (c): the capped responses re-run at 32,768 in a separate file.
# PREREG s11 2026-12-15 (added pairs) and its mistral-small-2603 OpenRouter route entry: slot -> the model ID sent.
S11_MODELS = {"gpt-5.4": "gpt-5.4-2026-03-05", "gpt-5.4-mini": "gpt-5.4-mini-2026-03-17",
              "mistral-large-4-0": "mistralai/Mistral-Large-4-1T-A52B:mistral",
              "mistral-small-2603": "mistralai/mistral-small-2603",
              "nemotron-3-ultra": "nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-BF16:fireworks-ai",
              "nemotron-3-super": "nvidia/NVIDIA-Nemotron-3-Super-120B-A12B-FP8:deepinfra"}
EXT_DIR = os.path.join(ROOT, "results", "extended")
CAP = {"raw.jsonl": 8192, "raw_rep2.jsonl": 8192, "raw_cap32k.jsonl": 32768}
REPLICATE = {"raw.jsonl": 1, "raw_rep2.jsonl": 2, "raw_cap32k.jsonl": 1}


def turns_reasoning_off(params):
    """True if any value in the (nested) reasoning params is an 'off' value: 'none', 'off', 'disabled', False, 0..."""
    if isinstance(params, dict):
        return any(turns_reasoning_off(v) for v in params.values())
    if isinstance(params, (list, tuple)):
        return any(turns_reasoning_off(v) for v in params)
    if isinstance(params, bool):
        return params is False
    if isinstance(params, (int, float)):
        return params == 0
    return isinstance(params, str) and params.strip().lower() in OFF_VALUES


def param_mismatches(r, fname, config=None, extended=False):
    config = config or CONFIG
    out = []
    if extended:
        if S11_MODELS.get(r["model"]) != r["model_id"]:
            out.append(f"slot/model_id {r['model']!r}/{r['model_id']!r} not in PREREG s11 2026-12-15")
    elif r["model_id"] not in PREREG_MODELS or r["model"] in S11_MODELS:
        out.append("model_id not in PREREG §3")
    slot = config.get(r["model"])
    if slot is None:
        out.append(f"model slot {r['model']!r} not in config")
    else:
        if r["model_id"] != slot["model"]:
            out.append(f"model slot {r['model']!r} maps to {slot['model']!r} in config, record has {r['model_id']!r}")
        want = slot.get("reasoning") or {}
        if r.get("reasoning_mode") != want.get("mode"):
            out.append(f"reasoning_mode {r.get('reasoning_mode')!r} != config {want.get('mode')!r}")
        if (r.get("reasoning_request_params") or {}) != (want.get("request_params") or {}):
            out.append(f"reasoning params {r.get('reasoning_request_params')!r} != config {want.get('request_params')!r}")
        if want.get("mode") == "on_via_params" and not r.get("reasoning_request_params"):
            out.append("switchable model (config) sent no reasoning params")
    if turns_reasoning_off(r.get("reasoning_request_params")):
        out.append(f"reasoning params turn reasoning off: {r.get('reasoning_request_params')!r}")
    if r["model_id"] == "gemini-3.5-flash" and dt.datetime.fromisoformat(r["ts"]) < GEMINI_FALLBACK_FROM:
        out.append("gemini-3.5-flash used before the §3 fallback deadline")
    if r["max_tokens"] != CAP[fname]:
        out.append(f"max_tokens {r['max_tokens']} != {CAP[fname]}")
    if r.get("replicate", 1) != REPLICATE[fname]:
        out.append(f"replicate {r.get('replicate', 1)} != {REPLICATE[fname]}")
    # §3: reasoning on wherever it can be switched on (checked above against config); never 'always_off'.
    mode = r.get("reasoning_mode")
    if mode not in ("on_via_params", "always_on"):
        out.append(f"reasoning_mode {mode!r}")
    if r["status"] == "ok":  # temperature_sent is written only once a request succeeded
        t, note = r.get("temperature_sent"), r.get("temperature_note")
        if not (t == 0 or (t is None and note)):
            out.append(f"temperature_sent {t!r} (note {note!r})")
        exp = (slot or {}).get("expected_provider")
        if extended and exp:
            if r.get("served_provider") != exp["name"]:
                out.append(f"served_provider {r.get('served_provider')!r} != pinned {exp['name']!r}")
            if r.get("provider_rate_check") is not True:
                out.append(f"provider_rate_check {r.get('provider_rate_check')!r} (billed rate not confirmed)")
    return out


def reparse(r):
    p = parse(r["response"])
    if r.get("finish_reason") == "length":
        p = "invalid"
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=os.path.join(ROOT, "results"))
    ap.add_argument("--out")
    a = ap.parse_args()
    d = os.path.abspath(a.dir)
    refuse_unfrozen(d)
    extended = d == os.path.abspath(EXT_DIR)
    a.out = a.out or os.path.join(d, "provenance_check.json")
    report = {"checked_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
              "not_stored": ["literal request body", "endpoint / base_url (provider)", "request headers"],
              "files": {}}
    for path in sorted(glob.glob(os.path.join(d, "raw*.jsonl"))):
        fname = os.path.basename(path)
        recs = [json.loads(l) for l in open(path) if l.strip()]
        status = collections.Counter(r["status"] for r in recs)
        pm, vm = [], []
        for r in recs:
            m = param_mismatches(r, fname, extended=extended)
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
