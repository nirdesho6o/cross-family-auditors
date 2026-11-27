#!/usr/bin/env python3
"""List model IDs from each provider's models endpoint (keys read from .env; never printed).

Writes the full raw responses to results/model_lists/<provider>.json and prints the entries whose
id matches GLM, Qwen, DeepSeek, Gemma, Gemini or Muse, with any context-limit fields returned.
No chat calls are made.
"""
import json
import os
import re
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAT = re.compile(r"glm|qwen|deepseek|gemma|gemini|muse", re.I)
CTX_KEYS = re.compile(r"context|token_limit|tokenlimit|max_.*tokens|max_model_len|input.*limit|output.*limit", re.I)


def env():
    out = {}
    for l in open(os.path.join(ROOT, ".env")):
        l = l.strip()
        if l and not l.startswith("#") and "=" in l:
            k, v = l.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def get(url, headers):
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, {"_error_body": e.read().decode(errors="replace")[:2000]}
    except Exception as e:  # noqa: BLE001
        return None, {"_error": repr(e)}


def ctx_fields(d, prefix=""):
    found = {}
    if isinstance(d, dict):
        for k, v in d.items():
            if isinstance(v, (dict, list)):
                found.update(ctx_fields(v, prefix + k + "."))
            elif CTX_KEYS.search(k):
                found[prefix + k] = v
    return found


def main():
    e = env()
    providers = {
        "adaption": ("https://api.prod.adaptionlabs.ai/api/v1/models",
                     {"Authorization": f"Bearer {e.get('ADAPTION_API_KEY', '')}"}),
        "meta": ("https://api.meta.ai/v1/models", {"Authorization": f"Bearer {e.get('META_API_KEY', '')}"}),
        "gemini": ("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000",
                   {"x-goog-api-key": e.get("GEMINI_API_KEY", "")}),
    }
    outdir = os.path.join(ROOT, "results", "model_lists")
    os.makedirs(outdir, exist_ok=True)
    for name, (url, h) in providers.items():
        status, body = get(url, {**h, "Accept": "application/json", "User-Agent": "model-list-script"})
        json.dump({"url": url, "status": status, "body": body}, open(os.path.join(outdir, f"{name}.json"), "w"), indent=1)
        items = body.get("data") or body.get("models") or [] if isinstance(body, dict) else body
        print(f"\n=== {name}  {url}  HTTP {status}  total entries: {len(items)}")
        if not items:
            print("  ", json.dumps(body)[:600])
            continue
        for it in items:
            mid = it.get("id") or it.get("name")
            if PAT.search(json.dumps(it.get("id") or it.get("name") or "")) or PAT.search(it.get("displayName", "")):
                extra = ctx_fields(it)
                if name == "gemini":
                    extra["supportedGenerationMethods"] = it.get("supportedGenerationMethods")
                    extra["thinking"] = it.get("thinking")
                print(f"  {mid}  {json.dumps(extra) if extra else '(no context fields returned)'}")


if __name__ == "__main__":
    main()
