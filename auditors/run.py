"""Run auditor models over cases, caching every response in results/raw.jsonl.

Cache key: (model name, case_id, prompt_hash, settings_hash, replicate). replicate is 1 for the
primary run (records written before the field existed count as 1); a replicate pass uses 2, 3, ...
so it never reuses another pass's responses. settings_hash covers everything
in the request except the prompt (model id, max_tokens, temperature, reasoning params), so a
response made under other settings is never reused. The file is append-only: every attempt that ends
(success, over_context, or an error after all retries) is written as one line, so failures are
logged and never dropped. A key counts as done when it has an `ok` or `over_context` line; keys
with only error lines are retried on the next run.

Usage:
  python3 -m auditors.run --models glm-5.3 --benchmark bfcl --cases ID1,ID2 [--limit N] [--dry]
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import hashlib
import json
import os
import random
import re
import threading
import time
import urllib.error
import urllib.request

from auditors.prompt import TEMPLATE_VERSION, parse, prompt_hash, render

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "results", "raw.jsonl")
_lock = threading.Lock()


class OverContext(Exception):
    pass


class Retryable(Exception):
    pass


class Fatal(Exception):
    pass


class QuotaExhausted(Exception):
    """A daily quota (e.g. Gemini free-tier requests/tokens per day) is used up: stop this model's
    run cleanly; the next run resumes from the cache."""


def load_dotenv(path=os.path.join(ROOT, ".env")):
    """Set env vars from .env without overriding ones already set. Values are never logged."""
    if not os.path.exists(path):
        return
    for line in open(path):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def load_config(path=os.path.join(ROOT, "config", "models.json")):
    cfg = json.load(open(path))
    out = {}
    for m in cfg["models"]:
        out[m["name"]] = {**cfg["defaults"], **m}
    return out


REASONING_MODES = ("on_via_params", "always_on", "always_off")


def check_runnable(m):
    """Refuse a model that is not fully configured, including an undeclared reasoning mode."""
    missing = [k for k in ("model", "base_url", "api_key_env", "api") if not m.get(k)]
    if missing:
        raise SystemExit(f"{m['name']}: not configured ({', '.join(missing)})")
    r = m.get("reasoning") or {}
    if r.get("mode") not in REASONING_MODES:
        raise SystemExit(f"{m['name']}: reasoning.mode must be one of {REASONING_MODES} (DESIGN.md section 9)")
    if r["mode"] == "on_via_params" and not r.get("request_params"):
        raise SystemExit(f"{m['name']}: reasoning.mode on_via_params needs request_params that turn reasoning on")


def settings_hash(m):
    s = {"model": m.get("model"), "max_tokens": m.get("max_tokens"), "temperature": m.get("temperature"),
         "reasoning": m.get("reasoning")}
    return hashlib.sha256(json.dumps(s, sort_keys=True).encode()).hexdigest()[:12]


def reasoning_tokens(usage):
    """Reasoning token count from the usage shapes OpenAI-compatible providers use; None if absent."""
    if not usage:
        return None
    for path in (("completion_tokens_details", "reasoning_tokens"), ("reasoning_tokens",),
                 ("output_tokens_details", "reasoning_tokens")):
        v = usage
        for k in path:
            v = v.get(k) if isinstance(v, dict) else None
        if v is not None:
            return v
    return None


def inferred_reasoning_tokens(usage):
    """total - prompt - completion, for providers (e.g. Gemini's OpenAI-compatible endpoint) that bill
    thinking tokens in total_tokens without reporting them. Recorded as *inferred*; None if not positive."""
    if not usage:
        return None
    t, p, c = usage.get("total_tokens"), usage.get("prompt_tokens"), usage.get("completion_tokens")
    if None in (t, p, c):
        return None
    d = t - p - c
    return d if d > 0 else None


_THOUGHT = re.compile(r"^\s*<thought>(.*?)</thought>\s*", re.S)


def split_inline_thought(text):
    """Gemma on the Gemini API returns its thinking inline as a leading <thought>...</thought> block.
    Returns (answer_text, thought_text or None)."""
    m = _THOUGHT.match(text or "")
    if not m:
        return text, None
    return text[m.end():], m.group(1)


DAILY_QUOTA = re.compile(r"per ?day|perday|requests_per_day|_per_day|daily", re.I)


# ---------------------------------------------------------------- provider pinning (HF router)

def provider_rate_check(exp, usage):
    """True if the billed cost equals the pinned provider's listed rates (USD per 1M tokens: input, output,
    cache read), False if it does not, None if it cannot be checked (no cost reported, or cached tokens without
    a listed cache-read rate). Tolerance 1% (+1e-8): the router's providers differ by far more than that."""
    if not usage or usage.get("cost") is None or exp.get("price_per_m") is None:
        return None
    pt, ct = usage.get("prompt_tokens"), usage.get("completion_tokens")
    if pt is None or ct is None:
        return None
    cached = ((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
    p_in, p_out = exp["price_per_m"][0], exp["price_per_m"][1]
    p_cache = exp["price_per_m"][2] if len(exp["price_per_m"]) > 2 else None
    if cached and p_cache is None:
        return None
    want = ((pt - cached) * p_in + cached * (p_cache or 0) + ct * p_out) / 1e6
    return abs(usage["cost"] - want) <= 0.01 * want + 1e-8


def check_provider(m, o):
    """PREREG s11 2026-12-15 pinning, enforced: a response not served by the pinned provider is a retryable error,
    never an ok record. 'Served by' needs both the response's provider field and a billed cost at that provider's
    listed rates: on 2026-12-16 the router's provider field said Fireworks on calls billed at baseten's rates."""
    exp = m.get("expected_provider")
    if not exp:
        return None, None
    served = o.get("provider")
    if served != exp["name"]:
        raise Retryable(f"WRONG_PROVIDER: served by {served!r}, pinned {exp['name']!r}")
    rate = provider_rate_check(exp, o.get("usage"))
    if rate is False:
        raise Retryable(f"WRONG_PROVIDER_RATE: billed {o['usage'].get('cost')} is not {exp['name']}'s listed rate "
                        f"for usage {json.dumps({k: o['usage'].get(k) for k in ('prompt_tokens', 'completion_tokens')})}")
    return served, rate


# ---------------------------------------------------------------- adapters

def openai_chat(m, prompt, temperature):
    key = os.environ.get(m["api_key_env"] or "", "")
    if not key:
        raise Fatal(f"env var {m['api_key_env']} not set")
    # the output cap's parameter name: 'max_tokens' unless the provider requires another (OpenAI reasoning models:
    # 'max_completion_tokens'); same cap value, so it is not part of settings_hash
    body = {"model": m["model"], "messages": [{"role": "user", "content": prompt}],
            m.get("max_tokens_param") or "max_tokens": m["max_tokens"]}
    if temperature is not None:
        body["temperature"] = temperature
    body.update((m.get("reasoning") or {}).get("request_params") or {})
    body.update(m.get("request_extra") or {})       # e.g. router routing options; not part of settings_hash
    req = urllib.request.Request(m["base_url"].rstrip("/") + "/chat/completions",
                                 data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(req, timeout=m["timeout_s"]) as r:
            o = json.load(r)
    except urllib.error.HTTPError as e:
        msg = e.read().decode(errors="replace")[:2000]
        low = msg.lower()
        unsupported_param = "unsupported parameter" in low or "unsupported_parameter" in low
        if e.code == 400 and not unsupported_param and any(s in low for s in ("context length", "context_length",
                                                                              "maximum context", "too long", "max_tokens",
                                                                              "token limit")):
            raise OverContext(msg)
        if e.code == 400 and "temperature" in low:
            raise Fatal("TEMPERATURE_UNSUPPORTED: " + msg)
        if e.code == 429 and DAILY_QUOTA.search(msg):
            raise QuotaExhausted(f"HTTP 429 daily quota: {msg}")
        if e.code in (408, 409, 425, 429) or e.code >= 500:
            raise Retryable(f"HTTP {e.code}: {msg}")
        raise Fatal(f"HTTP {e.code}: {msg}")
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        raise Retryable(repr(e))
    served, rate = check_provider(m, o)
    ch = (o.get("choices") or [{}])[0]
    msg = ch.get("message") or {}
    reasoning = msg.get("reasoning_content") or msg.get("reasoning") or ""
    reasoning = reasoning if isinstance(reasoning, str) else json.dumps(reasoning)
    text, thought = split_inline_thought(msg.get("content") or "")
    return {"text": text, "finish_reason": ch.get("finish_reason"),
            "usage": o.get("usage"), "model_version": o.get("model"),
            "reasoning_text": reasoning or thought or "",
            "reasoning_source": "field" if reasoning else ("inline_thought_tag" if thought else None),
            "served_provider": served if served is not None else o.get("provider"), "provider_rate_check": rate}


ADAPTERS = {"openai_chat": openai_chat}


# ---------------------------------------------------------------- cache

def load_cache(path=RAW):
    done, errors = {}, {}
    if os.path.exists(path):
        for l in open(path):
            if not l.strip():
                continue
            r = json.loads(l)
            k = (r["model"], r["case_id"], r["prompt_hash"], r.get("settings_hash"), r.get("replicate", 1))
            if r["status"] in ("ok", "over_context"):
                done[k] = r
            else:
                errors.setdefault(k, []).append(r)
    return done, errors


def append(rec, path=RAW):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with _lock, open(path, "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------- one call

_pace = {}


def _wait_turn(m, sleep):
    """Space requests to one model by min_interval_s (set from the provider's RPM limit)."""
    gap = m.get("min_interval_s")
    if not gap:
        return
    lock, last = _pace.setdefault(m["name"], (threading.Lock(), [0.0]))
    with lock:
        wait = last[0] + gap - time.monotonic()
        if wait > 0:
            sleep(wait)
        last[0] = time.monotonic()


def call_one(m, case, adapter=None, path=RAW, sleep=time.sleep, stop=None, replicate=1):
    if stop is not None and stop.is_set():
        return {"case_id": case["case_id"], "status": "skipped_quota", "parsed": None}
    prompt = render(case)
    ph = prompt_hash(prompt)
    adapter = adapter or ADAPTERS[m["api"]]
    temperature = m["temperature"]
    temp_note = None
    r = m.get("reasoning") or {}
    rec = {"model": m["name"], "model_id": m["model"], "family": m["family"], "case_id": case["case_id"],
           "replicate": replicate,
           "prompt_hash": ph, "settings_hash": settings_hash(m), "template_version": TEMPLATE_VERSION,
           "prompt_chars": len(prompt), "max_tokens": m["max_tokens"],
           "reasoning_mode": r.get("mode"), "reasoning_request_params": r.get("request_params"),
           "reasoning_sensitivity_flag": r.get("mode") in ("always_on", "always_off")}
    last_err = None
    for attempt in range(1, m["max_attempts"] + 1):
        try:
            _wait_turn(m, sleep)
            out = adapter(m, prompt, temperature)
            parsed = parse(out["text"])
            note = None
            if out.get("finish_reason") == "length":
                parsed, note = "invalid", "finish_reason=length (output truncated)"
            rec.update(status="ok", attempt=attempt, temperature_sent=temperature, temperature_note=temp_note,
                       response=out["text"], parsed=parsed, parse_note=note, finish_reason=out.get("finish_reason"),
                       usage=out.get("usage"), model_version=out.get("model_version"),
                       reasoning_tokens=reasoning_tokens(out.get("usage")),
                       reasoning_tokens_inferred=(None if reasoning_tokens(out.get("usage")) is not None
                                                  else inferred_reasoning_tokens(out.get("usage"))),
                       reasoning_text=out.get("reasoning_text") or None,
                       reasoning_source=out.get("reasoning_source"),
                       reasoning_chars=len(out.get("reasoning_text") or ""))
            if out.get("served_provider") is not None or m.get("expected_provider"):
                rec.update(served_provider=out.get("served_provider"), provider_rate_check=out.get("provider_rate_check"),
                           billed_cost=(out.get("usage") or {}).get("cost"))
            break
        except QuotaExhausted as e:
            rec.update(status="quota_exhausted", attempt=attempt, error=str(e)[:2000], parsed=None, retryable=True)
            if stop is not None:
                stop.set()
            break
        except OverContext as e:
            rec.update(status="over_context", attempt=attempt, error=str(e)[:2000], parsed=None)
            break
        except Fatal as e:
            if str(e).startswith("TEMPERATURE_UNSUPPORTED") and temperature is not None:
                temperature, temp_note = None, "provider rejected temperature; sent without it (provider default)"
                continue
            last_err = str(e)
            rec.update(status="error", attempt=attempt, error=last_err[:2000], parsed=None, retryable=False)
            break
        except Retryable as e:
            last_err = str(e)
            if attempt == m["max_attempts"]:
                rec.update(status="error", attempt=attempt, error=last_err[:2000], parsed=None, retryable=True)
                break
            sleep(min(120, 2 ** attempt) + random.random())
    rec["ts"] = dt.datetime.now(dt.timezone.utc).isoformat()
    append(rec, path)
    return rec


def run(models, cases, cfg, adapter=None, path=RAW, sleep=time.sleep, log=print, replicate=1):
    done, _ = load_cache(path)
    for name in models:
        m = cfg[name]
        sh = settings_hash(m)
        todo = [c for c in cases if (name, c["case_id"], prompt_hash(render(c)), sh, replicate) not in done]
        log(f"{name}: {len(cases) - len(todo)} cached, {len(todo)} to call")
        stop = threading.Event()
        with cf.ThreadPoolExecutor(m["concurrency"]) as ex:
            recs = list(ex.map(lambda c: call_one(m, c, adapter, path, sleep, stop, replicate), todo))
        for rec in recs:
            if rec["status"] != "skipped_quota":
                log(f"  {rec['case_id']} {rec['status']} parsed={rec.get('parsed')}"
                    + (f" err={rec.get('error', '')[:120]}" if rec["status"] in ("error", "quota_exhausted") else ""))
        if stop.is_set():
            left = sum(r["status"] in ("skipped_quota", "quota_exhausted") for r in recs)
            log(f"{name}: DAILY QUOTA EXHAUSTED - stopped cleanly, {left} cases left; re-run the same command "
                f"after the quota resets to resume from the cache")


def select_cases(benchmark=None, ids=None, limit=None):
    rows = [json.loads(l) for l in open(os.path.join(ROOT, "data", "cases.jsonl"))]
    rows = [r for r in rows if r["scorable"] and (not benchmark or r["benchmark"] == benchmark)]
    if ids:
        want = ids.split(",")
        rows = [r for r in rows if r["case_id"] in want]
        assert len(rows) == len(want), "some case ids not found / not scorable"
    return rows[:limit] if limit else rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--benchmark")
    ap.add_argument("--cases")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--dry", action="store_true", help="render and list, no calls")
    ap.add_argument("--raw", default=RAW, help="cache file (default results/raw.jsonl); use a separate file for exploratory re-runs")
    ap.add_argument("--max-tokens", type=int, help="override max_tokens for every model (exploratory re-runs only)")
    ap.add_argument("--replicate", type=int, default=1, help="replicate pass index (1 = primary run); part of the cache key")
    a = ap.parse_args()
    load_dotenv()
    cfg = load_config()
    if a.replicate != 1:
        assert os.path.abspath(a.raw) != os.path.abspath(RAW), "a replicate pass must write to a separate --raw file"
    if a.max_tokens:
        assert os.path.abspath(a.raw) != os.path.abspath(RAW), "--max-tokens override must write to a separate --raw file"
        cfg = {n: {**m, "max_tokens": a.max_tokens} for n, m in cfg.items()}
    cases = select_cases(a.benchmark, a.cases, a.limit)
    models = a.models.split(",")
    for n in models:
        check_runnable(cfg[n])
    if a.dry:
        for c in cases:
            p = render(c)
            print(c["case_id"], c["task"], len(p), prompt_hash(p))
        return
    run(models, cases, cfg, path=a.raw, replicate=a.replicate)


if __name__ == "__main__":
    main()
