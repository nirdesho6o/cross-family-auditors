#!/usr/bin/env bash
# Retry the access check for Gemini-API models that returned 503, spaced out (2026-11-24 user request).
# Each attempt's full report is kept in results/gemini_retries/<timestamp>.json; a model leaves the
# loop once its ping and context probe both succeed. Usage: retry_gemini_access.sh TRIES INTERVAL_S
set -u
cd "$(dirname "$0")/.."
todo="${3:-gemini-3.8-flash,gemma-4-31b-it}"
for i in $(seq 1 "$1"); do
  ts=$(TZ=Asia/Kolkata date +%Y-%m-%dT%H%M%S%z)
  python3 scripts/check_access.py --benchmarks bfcl --models "$todo" > /dev/null 2>&1
  cp results/access_check.json "results/gemini_retries/$ts.json"
  todo=$(python3 - "$todo" <<'PY'
import json, sys
left = []
for r in json.load(open("results/access_check.json")):
    ok = r.get("status") == "ok" and all("prompt_tokens" in p for p in (r.get("probes") or {}).values()) and r.get("probes")
    print(f"{r['model']}: {'OK' if ok else (r.get('status') or '')[:60] + ' ' + (r.get('error') or json.dumps(r.get('probes')))[:160]}", file=sys.stderr)
    if not ok: left.append(r["model"])
print(",".join(left))
PY
)
  echo "attempt $i at $ts -> still failing: ${todo:-none}"
  [ -z "$todo" ] && break
  if [ "$i" -lt "$1" ]; then sleep "$2"; fi
done
