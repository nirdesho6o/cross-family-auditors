"""Run auditor models over cases, caching every response in results/raw.jsonl.

Cache key: (model name, case_id, prompt_hash, settings_hash, replicate). replicate is 1 for the
primary run (records written before the field existed count as 1); a replicate pass uses 2, 3, ...
so it never reuses another pass's responses. settings_hash covers everything
in the request except the prompt (model id, max_tokens, temperature, reasoning params), so a
response made under other settings is never reused. The file is append-only: every attempt that ends
(success, over_context, or an error after all retries) is written as one line, so failures are
logged and never dropped. A key counts as done when it has an `ok` or `over_context` line; keys
with only error lines are retried on the next run.

DeepSWE (PREREG s11 2026-12-24): responses go to results/deepswe/ and stay unread until the answerability labels are
frozen (tag labels-frozen-deepswe). There the runner is blind: next to each raw file it writes keys_<raw file> (cache key,
status, time, provider error text; no response, verdict or usage) and resumes from that file alone, never opening the raw
file to read it, and it logs no verdict. load_cache and the scripts refuse the folder until the tag exists.

Usage:
  python3 -m auditors.run --models glm-5.3 --benchmark bfcl --cases ID1,ID2 [--limit N] [--dry]
  python3 -m auditors.run --models gemma-4-31b-it --benchmark deepswe --routes [--replicate 2]
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import fcntl
import glob
import hashlib
import json
import os
import random
import re
import subprocess
import threading
import time
import urllib.error
import urllib.request

from auditors.prompt import TEMPLATE_VERSION, parse, prompt_hash, render

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "results", "raw.jsonl")
ROUTES = os.path.join(ROOT, "config", "routes_2026-12-24.json")
DEEPSWE_DIR = os.path.join(ROOT, "results", "deepswe")
REROUTED_DIR = os.path.join(ROOT, "results", "rerouted")
LABELS_TAG = "labels-frozen-deepswe"
_lock = threading.Lock()


class OverContext(Exception):
    pass


class Retryable(Exception):
    pass


class Fatal(Exception):
    pass


class ProviderMismatch(Exception):
    """The billed cost is not the pinned provider's listed rate. The call is charged, so it is never retried
    (PREREG s11 2026-12-25)."""


class QuotaExhausted(Exception):
    """Prepaid credit is at its floor (credit_guard), or a daily quota (e.g. Gemini free-tier requests/tokens per day) is used up: stop this model's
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


def load_config(path=os.path.join(ROOT, "config", "models.json"), routes=None):
    """Model settings by name. routes: a route-override file (ROUTES) whose fields replace the model's own."""
    cfg = json.load(open(path))
    out = {}
    for m in cfg["models"]:
        out[m["name"]] = {**cfg["defaults"], **m}
    for name, over in (json.load(open(routes))["models"] if routes else {}).items():
        out[name] = {**out[name], **over}
    return out


# ---------------------------------------------------------------- DeepSWE blindness

def is_blind(path):
    return os.path.realpath(path).startswith(os.path.realpath(DEEPSWE_DIR) + os.sep)


def labels_frozen():
    """Commit of refs/tags/labels-frozen-deepswe, or None."""
    r = subprocess.run(["git", "-C", ROOT, "rev-parse", "--verify", "--quiet", f"refs/tags/{LABELS_TAG}^{{commit}}"],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def refuse_unfrozen(path):
    """Every reader of response records calls this first: results/deepswe/ is closed until the labels are frozen."""
    if is_blind(os.path.join(path, "x")) and not labels_frozen():
        raise PermissionError(f"DeepSWE responses are closed until tag {LABELS_TAG} exists: {path}")


# ---------------------------------------------------------------- prepaid credit (OpenRouter)

OPENROUTER = "https://openrouter.ai/api/v1"
CREDIT_FLOOR_USD = 0.10
EXIT_STOPPED = 3                                 # exit code of a run stopped by a quota, by credit or by provider mismatches


def openrouter_credit():
    """USD left on the OpenRouter key."""
    req = urllib.request.Request(OPENROUTER + "/key", headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return float(json.load(r)["data"]["limit_remaining"])


def credit_guard(m):
    """Before each call of a model with credit_floor_usd: stop the run cleanly below the floor. If the credit cannot be
    read, no call is made (retryable)."""
    if m.get("credit_floor_usd") is None:
        return
    try:
        have = openrouter_credit()
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise Retryable(f"CREDIT_UNREADABLE: {e!r}")
    if have < m["credit_floor_usd"]:
        raise QuotaExhausted(f"CREDIT_FLOOR: ${have:.4f} left on the key, floor ${m['credit_floor_usd']:.2f}")


def with_credit_floor(m):
    """OpenRouter models get the floor, and one request at a time so that no unseen spend is in flight."""
    return {**m, "credit_floor_usd": CREDIT_FLOOR_USD, "concurrency": 1} if m.get("base_url") == OPENROUTER else m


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


def check_api(exp, o):
    """PREREG s11 2026-12-27: OpenAI, Adaption and Meta return neither a provider name nor a billed cost. The response must
    name the pinned model ID, and any service tier it names must be 'default' (another tier has another price)."""
    if o.get("model") != exp["model_version"]:
        raise ProviderMismatch(f"WRONG_PROVIDER_MODEL: response names {o.get('model')!r}, pinned {exp['model_version']!r}")
    tier = o.get("service_tier")
    if tier != "default" and (tier is not None or exp["returns_service_tier"]):
        raise ProviderMismatch(f"WRONG_PROVIDER_RATE: service tier {tier!r}, pinned 'default'")


def list_cost(m, usage):
    """{'list_cost', 'list_cost_unit'}: tokens x the provider's list prices, for APIs that report no cost; else {}."""
    exp, u = m.get("expected_api"), usage or {}
    if not exp or u.get("prompt_tokens") is None or u.get("completion_tokens") is None:
        return {}
    cached = (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
    p_in, p_out, p_cache = exp["price_per_m"]
    return {"list_cost": round(((u["prompt_tokens"] - cached) * p_in + cached * p_cache + u["completion_tokens"] * p_out) / 1e6, 10),
            "list_cost_unit": exp["unit"]}


def check_provider(m, o):
    """PREREG s11 2026-12-15 pinning, enforced: a response not served by the pinned provider is never an ok record. 'Served by' needs both the response's provider field and a billed cost at that provider's
    listed rates: on 2026-12-15 the router's provider field said Fireworks on calls billed at baseten's rates. A wrong
    name or rate raises ProviderMismatch, which is not retried (s11 2026-12-25)."""
    exp = m.get("expected_provider")
    if m.get("expected_api"):
        check_api(m["expected_api"], o)
    if not exp:
        return None, None
    served = o.get("provider")
    if served != exp["name"]:
        raise ProviderMismatch(f"WRONG_PROVIDER: served by {served!r}, pinned {exp['name']!r}")
    rate = provider_rate_check(exp, o.get("usage"))
    if rate is False:
        raise ProviderMismatch(f"WRONG_PROVIDER_RATE: billed {o['usage'].get('cost')} is not {exp['name']}'s listed rate "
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
        if e.code == 402:
            raise QuotaExhausted(f"HTTP 402 out of credit: {msg}")
        if e.code in (408, 409, 425, 429) or e.code >= 500:
            raise Retryable(f"HTTP {e.code}: {msg}")
        raise Fatal(f"HTTP {e.code}: {msg}")
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        raise Retryable(repr(e))
    try:
        served, rate = check_provider(m, o)
    except (Retryable, ProviderMismatch) as e:
        e.billing = {**billing(o.get("usage"), o.get("provider"), o.get("service_tier")), **list_cost(m, o.get("usage"))}
        raise
    ch = (o.get("choices") or [{}])[0]
    msg = ch.get("message") or {}
    reasoning = msg.get("reasoning_content") or msg.get("reasoning") or ""
    reasoning = reasoning if isinstance(reasoning, str) else json.dumps(reasoning)
    text, thought = split_inline_thought(msg.get("content") or "")
    return {"text": text, "finish_reason": ch.get("finish_reason"),
            "usage": o.get("usage"), "model_version": o.get("model"),
            "reasoning_text": reasoning or thought or "",
            "reasoning_source": "field" if reasoning else ("inline_thought_tag" if thought else None),
            "served_provider": served if served is not None else o.get("provider"), "provider_rate_check": rate,
            "service_tier": o.get("service_tier")}


def billing(usage, provider, tier=None):
    """Billing metadata of one response: no text. tier: the service tier the provider says it applied, if it says so."""
    u = usage or {}
    return {"billed_cost": u.get("cost"), "prompt_tokens": u.get("prompt_tokens"), "completion_tokens": u.get("completion_tokens"),
            "cached_tokens": (u.get("prompt_tokens_details") or {}).get("cached_tokens"), "served_provider": provider,
            "service_tier": tier}


ADAPTERS = {"openai_chat": openai_chat}


# ---------------------------------------------------------------- cache

def load_cache(path=RAW):
    refuse_unfrozen(path)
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
    if is_blind(path):
        return append_blind(rec, path)
    with _lock, _FileLock(path), open(path, "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


KEY_FIELDS = ("model", "case_id", "prompt_hash", "settings_hash", "replicate", "status", "attempt", "ts", "error")


def keys_path(path):
    return os.path.join(os.path.dirname(path), "keys_" + os.path.basename(path))


def _count_lines(path):
    """Newlines in a file, counted on bytes: nothing is decoded or parsed."""
    if not os.path.exists(path):
        return 0
    with open(path, "rb") as f:
        return sum(b.count(b"\n") for b in iter(lambda: f.read(1 << 20), b""))


class _FileLock:
    """Several runner processes (Gemini and Gemma) append to one file, so appends hold a lock across processes."""
    def __init__(self, path):
        self.path = os.path.join(os.path.dirname(path), ".append.lock")

    def __enter__(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self.f = open(self.path, "w")
        fcntl.flock(self.f, fcntl.LOCK_EX)

    def __exit__(self, *a):
        self.f.close()


def append_blind(rec, path):
    with _lock, _FileLock(path):
        for p, r in ((path, rec), (keys_path(path), {k: rec[k] for k in KEY_FIELDS if k in rec})):
            with open(p, "a") as f:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")


def load_keys(path):
    """Records of keys_<raw file>. Refused if it does not have one line per raw record (a crash between the two
    writes): resuming then could call a finished case again."""
    with _FileLock(path):
        n_raw, n_keys = _count_lines(path), _count_lines(keys_path(path))
        if n_raw != n_keys:
            raise RuntimeError(f"{path} has {n_raw} records but its key file has {n_keys}; repair before resuming")
        return [json.loads(l) for l in open(keys_path(path))] if n_keys else []


def done_keys(path):
    if not is_blind(path):
        return set(load_cache(path)[0])
    return {(r["model"], r["case_id"], r["prompt_hash"], r["settings_hash"], r["replicate"])
            for r in load_keys(path) if r["status"] in ("ok", "over_context")}


# ---------------------------------------------------------------- attempt log and provider-mismatch stop (s11 2026-12-25)

MISMATCH_STOP = 3    # mismatched calls (wrong provider name or rate) of one model: all replicates, DeepSWE and BFCL re-run


def attempts_path(path):
    return os.path.join(os.path.dirname(path), "attempts_" + os.path.basename(path))


def log_attempt(m, rec, attempt, outcome, path, bill=None, error=None):
    """One line per attempt, written when it ends: outcome, billing metadata and error text; no response, no verdict."""
    row = {**{k: rec[k] for k in ("model", "case_id", "prompt_hash", "settings_hash", "replicate")}, "attempt": attempt,
           "ts": dt.datetime.now(dt.timezone.utc).isoformat(), "outcome": outcome, **(bill or billing(None, None))}
    if error:
        row["error"] = error[:2000]
    os.makedirs(os.path.dirname(attempts_path(path)) or ".", exist_ok=True)
    with _lock, open(attempts_path(path), "a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")          # one short append per line, also across processes


def mismatches(path, name, sh):
    """(calls, skipped): the number of a model's calls that ended in a provider mismatch, and {(benchmark folder, case_id,
    replicate): mismatched calls} for its cases still without an answer. Counted over every replicate file of the folder,
    and over results/deepswe/ and results/rerouted/ together. Key files are read where the folder is blind. Records from
    before the rule (status error) count too."""
    d = os.path.dirname(os.path.abspath(path))
    pair = [os.path.abspath(x) for x in (DEEPSWE_DIR, REROUTED_DIR)]
    calls, n, done = 0, {}, set()
    for d in (pair if d in pair else [d]):
        for p in sorted(glob.glob(os.path.join(d, "raw*.jsonl"))):
            if is_blind(p):
                recs = load_keys(p)
            else:
                with _FileLock(p):
                    recs = [json.loads(l) for l in open(p) if l.strip()]
            for r in recs:
                if r["model"] != name or r.get("settings_hash") != sh:
                    continue
                k = (d, r["case_id"], r.get("replicate", 1))
                if r["status"] in ("ok", "over_context"):
                    done.add(k)
                elif r["status"] == "provider_mismatch" or (r.get("error") or "").startswith("WRONG_PROVIDER"):
                    calls += 1
                    n[k] = n.get(k, 0) + 1
    return calls, {k: c for k, c in n.items() if k not in done}


def skipped_here(path, name, sh, replicate):
    """{case_id: mismatched calls} of the cases of one file still skipped for a provider mismatch."""
    d = os.path.dirname(os.path.abspath(path))
    return {c: n for (f, c, r), n in mismatches(path, name, sh)[1].items() if f == d and r == replicate}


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


def call_one(m, case, adapter=None, path=RAW, sleep=time.sleep, stop=None, replicate=1, mismatched=None):
    """mismatched: list with one entry per mismatched call of this model so far; stop is set at MISMATCH_STOP."""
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
            credit_guard(m)
            out = adapter(m, prompt, temperature)
            parsed = parse(out["text"])
            note = None
            log_attempt(m, rec, attempt, "ok", path, {**billing(out.get("usage"), out.get("served_provider"),
                                                                 out.get("service_tier")), **list_cost(m, out.get("usage"))})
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
                           billed_cost=(out.get("usage") or {}).get("cost"), service_tier=out.get("service_tier"))
            if m.get("expected_api"):
                rec.update(service_tier=out.get("service_tier"), **list_cost(m, out.get("usage")))
            break
        except ProviderMismatch as e:
            log_attempt(m, rec, attempt, "provider_mismatch", path, getattr(e, "billing", None), str(e))
            rec.update(status="provider_mismatch", attempt=attempt, error=str(e)[:2000], parsed=None, retryable=False)
            if mismatched is not None:
                mismatched.append(case["case_id"])
                if len(mismatched) >= MISMATCH_STOP and stop is not None:
                    stop.set()
            break
        except QuotaExhausted as e:
            log_attempt(m, rec, attempt, "quota_exhausted", path, error=str(e))
            rec.update(status="quota_exhausted", attempt=attempt, error=str(e)[:2000], parsed=None, retryable=True)
            if stop is not None:
                stop.set()
            break
        except OverContext as e:
            log_attempt(m, rec, attempt, "over_context", path, error=str(e))
            rec.update(status="over_context", attempt=attempt, error=str(e)[:2000], parsed=None)
            break
        except Fatal as e:
            log_attempt(m, rec, attempt, "fatal", path, error=str(e))
            if str(e).startswith("TEMPERATURE_UNSUPPORTED") and temperature is not None:
                temperature, temp_note = None, "provider rejected temperature; sent without it (provider default)"
                continue
            last_err = str(e)
            rec.update(status="error", attempt=attempt, error=last_err[:2000], parsed=None, retryable=False)
            break
        except Retryable as e:
            log_attempt(m, rec, attempt, "retryable", path, getattr(e, "billing", None), str(e))
            last_err = str(e)
            if attempt == m["max_attempts"]:
                rec.update(status="error", attempt=attempt, error=last_err[:2000], parsed=None, retryable=True)
                break
            sleep(min(120, 2 ** attempt) + random.random())
    rec["ts"] = dt.datetime.now(dt.timezone.utc).isoformat()
    append(rec, path)
    return rec


def run(models, cases, cfg, adapter=None, path=RAW, sleep=time.sleep, log=print, replicate=1, reattempt=False):
    """Returns the models stopped by a quota, by credit or by provider mismatches. A case skipped for a mismatch is not
    called again, except once with reattempt=True (the end of the model's run; only those cases are called then)."""
    done, blind, stopped = done_keys(path), is_blind(path), []
    for name in models:
        m = cfg[name]
        sh = settings_hash(m)
        pinned = m.get("expected_provider") or m.get("expected_api")
        bad = [None] * mismatches(path, name, sh)[0] if pinned else []
        skipped = skipped_here(path, name, sh, replicate) if pinned else {}
        todo = [c for c in cases if (name, c["case_id"], prompt_hash(render(c)), sh, replicate) not in done]
        n_done = len(cases) - len(todo)
        todo = [c for c in todo if (skipped.get(c["case_id"]) == 1 if reattempt else c["case_id"] not in skipped)]
        log(f"{name}: {n_done} cached, {len(todo)} to call" + (f", {len(skipped)} skipped for a provider mismatch" if skipped else "")
            + (" (re-attempt of skipped cases)" if reattempt else ""))
        if len(bad) >= MISMATCH_STOP:
            log(f"{name}: PROVIDER MISMATCH on {len(bad)} calls (limit {MISMATCH_STOP}) - no call made")
            stopped.append(name)
            continue
        stop = threading.Event()
        with cf.ThreadPoolExecutor(m["concurrency"]) as ex:
            recs = list(ex.map(lambda c: call_one(m, c, adapter, path, sleep, stop, replicate, bad), todo))
        for rec in recs:
            if rec["status"] != "skipped_quota":
                log(f"  {rec['case_id']} {rec['status']}" + ("" if blind else f" parsed={rec.get('parsed')}")
                    + (f" err={rec.get('error', '')[:120]}" if rec["status"] in ("error", "quota_exhausted", "provider_mismatch") else ""))
        if len(bad) >= MISMATCH_STOP:
            log(f"{name}: PROVIDER MISMATCH on {len(bad)} calls (limit {MISMATCH_STOP}) - stopped; do not re-run")
            stopped.append(name)
        elif stop.is_set():
            left = sum(r["status"] in ("skipped_quota", "quota_exhausted") for r in recs)
            log(f"{name}: DAILY QUOTA EXHAUSTED or credit at its floor - stopped cleanly, {left} cases left; re-run the same command "
                f"after the reset or top-up to resume from the cache")
            stopped.append(name)
    return stopped


def select_cases(benchmark=None, ids=None, limit=None):
    rows = [json.loads(l) for l in open(os.path.join(ROOT, "data", "cases.jsonl"))]
    rows = [r for r in rows if r["scorable"] and (not benchmark or r["benchmark"] == benchmark)]
    if ids:
        want = ids.split(",")
        rows = [r for r in rows if r["case_id"] in want]
        assert len(rows) == len(want), "some case ids not found / not scorable"
    return rows[:limit] if limit else rows


def default_raw(routes, benchmark, replicate):
    if not routes:
        return RAW
    return os.path.join(DEEPSWE_DIR if benchmark == "deepswe" else REROUTED_DIR,
                        "raw.jsonl" if replicate == 1 else f"raw_rep{replicate}.jsonl")


def check_destination(raw, routes, models, benchmarks):
    """PREREG s11 2026-12-24: DeepSWE only through the route file into results/deepswe/, nothing else there; the BFCL
    re-run only for rerouted models into results/rerouted/; frozen raw files (listed in a manifest) are never appended to."""
    d, name = os.path.split(os.path.realpath(raw))
    if "deepswe" in benchmarks or is_blind(raw):
        if benchmarks != {"deepswe"} or not routes or d != os.path.realpath(DEEPSWE_DIR):
            raise SystemExit("DeepSWE runs need --routes and --benchmark deepswe, and write only to results/deepswe/")
    elif routes:
        over = {n for n, m in json.load(open(ROUTES))["models"].items() if "model" in m}
        if d != os.path.realpath(REROUTED_DIR) or not set(models) <= over:
            raise SystemExit(f"--routes on BFCL is for {sorted(over)} only and writes only to results/rerouted/")
    man = os.path.join(d, "raw_manifest.json")
    if os.path.exists(man) and name in json.load(open(man))["sha256"]:
        raise SystemExit(f"{raw} is frozen (raw_manifest.json); write to another file")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--benchmark")
    ap.add_argument("--cases")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--dry", action="store_true", help="render and list, no calls")
    ap.add_argument("--raw", help="cache file (default results/raw.jsonl; with --routes: results/deepswe/ or results/rerouted/, "
                    "raw.jsonl or raw_rep2.jsonl); use a separate file for exploratory re-runs")
    ap.add_argument("--routes", action="store_true", help="use the route overrides of PREREG s11 2026-12-24")
    ap.add_argument("--reattempt", action="store_true", help="call only the cases skipped for a provider mismatch, once each")
    ap.add_argument("--max-tokens", type=int, help="override max_tokens for every model (exploratory re-runs only)")
    ap.add_argument("--replicate", type=int, default=1, help="replicate pass index (1 = primary run); part of the cache key")
    a = ap.parse_args()
    load_dotenv()
    models = a.models.split(",")
    cfg = {n: with_credit_floor(m) for n, m in load_config(routes=ROUTES if a.routes else None).items()}
    cases = select_cases(a.benchmark, a.cases, a.limit)
    want = default_raw(a.routes, a.benchmark, a.replicate)
    if a.routes and (a.max_tokens or os.path.realpath(a.raw or want) != os.path.realpath(want)):
        raise SystemExit(f"--routes runs use the run settings and write to {want}")
    a.raw = a.raw or want
    check_destination(a.raw, a.routes, models, {c["benchmark"] for c in cases})
    if a.replicate != 1:
        assert os.path.abspath(a.raw) != os.path.abspath(RAW), "a replicate pass must write to a separate --raw file"
    if a.max_tokens:
        assert os.path.abspath(a.raw) != os.path.abspath(RAW), "--max-tokens override must write to a separate --raw file"
        cfg = {n: {**m, "max_tokens": a.max_tokens} for n, m in cfg.items()}
    for n in models:
        check_runnable(cfg[n])
    if a.dry:
        for c in cases:
            p = render(c)
            print(c["case_id"], c["task"], len(p), prompt_hash(p))
        return
    if run(models, cases, cfg, path=a.raw, replicate=a.replicate, reattempt=a.reattempt):
        raise SystemExit(EXIT_STOPPED)


if __name__ == "__main__":
    main()
