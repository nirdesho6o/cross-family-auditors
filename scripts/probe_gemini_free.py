#!/usr/bin/env python3
"""Free-tier access probe for Gemini API candidates (one-off, 2026-11-24).

For each model: a ping with the real run settings (temperature 0, max_tokens 8192,
reasoning_effort medium) via the OpenAI-compatible endpoint, recording HTTP status, any rate-limit
headers and any quota details in a 429 body; on success, one context probe with the largest BFCL
prompt (reply OK). Writes results/gemini_free_probe.json. Keys are read from .env and never printed.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from auditors.prompt import render  # noqa: E402
from auditors.run import load_dotenv, reasoning_tokens, select_cases  # noqa: E402

BASE = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"


def call(model, prompt):
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "max_tokens": 8192,
            "temperature": 0, "reasoning_effort": "medium"}
    req = urllib.request.Request(BASE, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json",
                                          "Authorization": f"Bearer {os.environ['GEMINI_API_KEY']}"})
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            hdr = {k: v for k, v in r.headers.items() if "limit" in k.lower() or "quota" in k.lower() or "retry" in k.lower()}
            return {"http": r.status, "headers": hdr, "body": json.load(r), "secs": round(time.time() - t, 1)}
    except urllib.error.HTTPError as e:
        hdr = {k: v for k, v in e.headers.items() if "limit" in k.lower() or "quota" in k.lower() or "retry" in k.lower()}
        raw = e.read().decode(errors="replace")
        try:
            b = json.loads(raw)
        except ValueError:
            b = raw[:3000]
        return {"http": e.code, "headers": hdr, "body": b, "secs": round(time.time() - t, 1)}


def summary(o):
    if o["http"] != 200:
        return {"http": o["http"], "headers": o["headers"], "error": o["body"]}
    b = o["body"]
    ch = (b.get("choices") or [{}])[0]
    msg = ch.get("message") or {}
    return {"http": 200, "headers": o["headers"], "model_version": b.get("model"), "finish_reason": ch.get("finish_reason"),
            "text": (msg.get("content") or "")[:200], "usage": b.get("usage"),
            "reasoning_tokens": reasoning_tokens(b.get("usage")), "secs": o["secs"]}


def main():
    load_dotenv()
    models = sys.argv[1].split(",")
    cs = select_cases("bfcl")
    big = max(cs, key=lambda c: len(render(c)))
    probe = render(big) + "\n\n(Access check only: do not evaluate the above. Reply with only the word OK.)"
    out = []
    for m in models:
        row = {"model": m, "ping": summary(call(m, "Reply with only the word OK."))}
        if row["ping"]["http"] == 200:
            row["probe"] = {"case_id": big["case_id"], **summary(call(m, probe))}
        out.append(row)
        print(json.dumps(row)[:1500])
    json.dump(out, open(os.path.join(ROOT, "results", "gemini_free_probe.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
