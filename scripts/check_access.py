#!/usr/bin/env python3
"""Access + context check for every configured model. Makes real API calls (small).

For each model with an id: (1) key env var present, (2) tiny call succeeds and returns a model
version, (3) context probe: the largest scorable prompt in the given benchmark(s), wrapped with a
neutral 'reply OK' instruction (no verdict asked), to read the real prompt token count from
`usage`, compared with the documented limit minus max_tokens. Writes results/access_check.json.
Nothing here is used as an auditor response.

Usage: python3 -m scripts.check_access --benchmarks bfcl[,deepswe] [--models a,b] [--out PATH]
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from auditors.prompt import render  # noqa: E402
from auditors.run import (ADAPTERS, ROUTES, Fatal, OverContext, QuotaExhausted, ProviderMismatch, Retryable, inferred_reasoning_tokens, check_runnable, load_config, load_dotenv,
                          reasoning_tokens, select_cases)  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--benchmarks", default="bfcl")
    ap.add_argument("--models")
    ap.add_argument("--routes", action="store_true", help="use the route overrides of PREREG s11 2026-12-24")
    ap.add_argument("--out", default=os.path.join(ROOT, "results", "access_check.json"))
    a = ap.parse_args()
    load_dotenv()
    cfg = load_config(routes=ROUTES if a.routes else None)
    names = a.models.split(",") if a.models else list(cfg)
    largest = {}
    for b in a.benchmarks.split(","):
        cs = select_cases(b)
        c = max(cs, key=lambda c: len(render(c)))
        largest[b] = (c["case_id"], render(c))
    report = []
    for n in names:
        m = cfg[n]  # the real run settings (reasoning ON, max_tokens 8192): also validates reasoning params
        row = {"model": n, "model_id": m["model"], "family": m["family"],
               "reasoning_mode": (m.get("reasoning") or {}).get("mode"),
               "context_limit_documented": m.get("context_limit_documented"), "max_tokens_run": m["max_tokens"],
               "reasoning_request_params": (m.get("reasoning") or {}).get("request_params")}
        try:
            check_runnable(m)
        except SystemExit as e:
            row["status"] = f"not_configured: {e}"; report.append(row); continue
        if not os.environ.get(m["api_key_env"] or ""):
            row["status"] = f"key_missing ({m['api_key_env']})"; report.append(row); continue
        base = ADAPTERS[m["api"]]
        temp = {"t": m["temperature"]}

        def ad(m, prompt, _t):
            """Same temperature fallback as the runner: if the provider rejects temperature, send none (recorded)."""
            try:
                return base(m, prompt, temp["t"])
            except Fatal as e:
                if str(e).startswith("TEMPERATURE_UNSUPPORTED") and temp["t"] is not None:
                    temp["t"] = None
                    row["temperature_note"] = "provider rejected temperature; sent without it (provider default)"
                    return base(m, prompt, None)
                raise
        try:
            o = ad(m, "Reply with only the word OK.", m["temperature"])
            row.update(status="ok", ping_reply=o["text"][:40], model_version=o.get("model_version"), ping_usage=o.get("usage"),
                       ping_finish_reason=o.get("finish_reason"),
                       ping_reasoning_tokens=reasoning_tokens(o.get("usage")),
                       ping_reasoning_tokens_inferred=inferred_reasoning_tokens(o.get("usage")),
                       ping_reasoning_source=o.get("reasoning_source"),
                       ping_reasoning_chars=len(o.get("reasoning_text") or ""),
                       served_provider=o.get("served_provider"), provider_rate_check=o.get("provider_rate_check"))
            # Weak evidence only (a trivial prompt may need little reasoning); the dry run is the real check.
            if row["reasoning_mode"] == "on_via_params" and not row["ping_reasoning_tokens"] and not row["ping_reasoning_chars"]:
                row["reasoning_check"] = "NO_REASONING_SEEN: switch may be ignored; user decides on reclassification"
        except (Fatal, Retryable, OverContext, QuotaExhausted, ProviderMismatch) as e:
            row.update(status="ping_failed", error=str(e)[:500]); report.append(row); continue
        row["probes"] = {}
        for b, (cid, p) in largest.items():
            probe = p + "\n\n(Access check only: do not evaluate the above. Reply with only the word OK.)"
            try:
                o = ad(m, probe, m["temperature"])
                pt = (o.get("usage") or {}).get("prompt_tokens")
                lim = m.get("context_limit_documented")
                fits = None if (pt is None or lim is None) else pt + m["max_tokens"] <= lim
                row["probes"][b] = {"case_id": cid, "prompt_chars": len(probe), "prompt_tokens": pt, "fits": fits,
                                    "usage": o.get("usage")}
            except OverContext as e:
                row["probes"][b] = {"case_id": cid, "prompt_chars": len(probe), "over_context": str(e)[:300], "fits": False}
            except (Fatal, Retryable, QuotaExhausted, ProviderMismatch) as e:
                row["probes"][b] = {"case_id": cid, "error": str(e)[:300]}
        report.append(row)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as fh:
        json.dump(report, fh, indent=1)
    for r in report:
        print(f"{r['model']:15} {r['status'][:70]:70} reasoning={r.get('reasoning_mode')} version={r.get('model_version')} "
              f"reasoning_tokens={r.get('ping_reasoning_tokens')} {r.get('reasoning_check', '')} probes={r.get('probes')}")


if __name__ == "__main__":
    main()
