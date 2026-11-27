#!/usr/bin/env bash
# Resume gemini-3.5-flash after each free-tier daily quota reset (20 requests/day/model; reset ~08:00 UTC
# per Google's retryDelay) until run 1 (results/raw.jsonl) and then the replicate pass
# (results/raw_rep2.jsonl, --replicate 2) both have 44/44. Each run stops cleanly on the daily-quota 429
# and resumes from the cache.
#
# Robust to suspend (2026-11-27; the previous version slept once for ~24 h, and a suspended machine
# froze that sleep, so it woke ~9 h late):
#   - it re-execs itself under `systemd-inhibit --what=sleep` so idle/explicit suspend is blocked while it
#     runs (lid-close suspend still happens: logind ignores sleep inhibitors for the lid by default);
#   - it never sleeps long: it polls the wall clock every POLL_S seconds, so after any suspend or clock
#     jump it notices within POLL_S that the reset time has passed;
#   - "quota available" is checked by trying: a run that stops at once on the daily 429 costs nothing, and
#     the next attempt is then the next 08:10 UTC.
# One instance at a time (flock). Gives up at DEADLINE_DAYS after start.
#
# Usage: scripts/gemini_daily.sh [DEADLINE_DAYS=8]
set -u
cd "$(dirname "$0")/.."
if [ -z "${GEMINI_DAILY_INHIBITED:-}" ] && command -v systemd-inhibit > /dev/null; then
  export GEMINI_DAILY_INHIBITED=1
  exec systemd-inhibit --what=sleep --mode=block --who="gemini_daily.sh" \
       --why="gemini-3.5-flash daily resume (cross-family-auditors)" "$0" "$@"
fi
exec 9> results/.gemini_daily.lock
flock -n 9 || { echo "$(date -u +%FT%TZ) another gemini_daily.sh is running; exiting"; exit 1; }

M=gemini-3.5-flash; DEADLINE=$(( $(date -u +%s) + ${1:-8} * 86400 )); POLL_S=${POLL_S:-300}
log() { echo "$(date -u +%FT%TZ) $*"; }
done_count() {  # $1 raw file, $2 replicate
  python3 - "$1" "$2" <<'PY'
import json, sys
sys.path.insert(0, ".")
from auditors.run import load_cache, load_config, settings_hash
from auditors.prompt import prompt_hash, render
from auditors.run import select_cases
m = load_config()["gemini-3.5-flash"]; sh = settings_hash(m)
done, _ = load_cache(sys.argv[1])
cs = select_cases("bfcl")
print(sum(("gemini-3.5-flash", c["case_id"], prompt_hash(render(c)), sh, int(sys.argv[2])) in done for c in cs))
PY
}
next_reset() {  # next 08:10 UTC strictly after now (10 min after the observed reset)
  local now t; now=$(date -u +%s); t=$(date -u -d "today 08:10" +%s)
  [ "$now" -ge "$t" ] && t=$(date -u -d "tomorrow 08:10" +%s); echo "$t"
}
attempt() {  # one pass of whatever is unfinished; returns 0 when both passes are complete
  local r1 r2
  r1=$(done_count results/raw.jsonl 1)
  if [ "$r1" -lt 44 ]; then
    log "run 1: $r1/44 done, resuming"
    python3 -u -m auditors.run --models $M --benchmark bfcl >> results/run_bfcl_gemini35_daily.log 2>&1
    r1=$(done_count results/raw.jsonl 1); log "run 1 now $r1/44"
  fi
  [ "$r1" -lt 44 ] && return 1
  # never write raw_rep2.jsonl while another model's replicate pass is still writing it
  while pgrep -af "auditors.run" | grep "raw_rep2" | grep -v -- "$M" > /dev/null; do sleep 60; done
  r2=$(done_count results/raw_rep2.jsonl 2)
  if [ "$r2" -lt 44 ]; then
    log "replicate 2: $r2/44 done, resuming"
    python3 -u -m auditors.run --models $M --benchmark bfcl --replicate 2 --raw results/raw_rep2.jsonl >> results/run_bfcl_gemini35_rep2_daily.log 2>&1
    r2=$(done_count results/raw_rep2.jsonl 2); log "replicate 2 now $r2/44"
  fi
  [ "$r2" -ge 44 ]
}

log "driver start (pid $$; inhibitor: ${GEMINI_DAILY_INHIBITED:-none}; poll ${POLL_S}s)"
quota_used_since_reset() {  # exit 0 if the newest gemini record (either file) is a daily-quota stop after the last reset
  python3 - <<'PY'
import datetime as dt, json, sys
now = dt.datetime.now(dt.timezone.utc)
reset = now.replace(hour=8, minute=0, second=0, microsecond=0)
if now < reset:
    reset -= dt.timedelta(days=1)
last = None
for f in ("results/raw.jsonl", "results/raw_rep2.jsonl"):
    for l in open(f):
        if '"gemini-3.5-flash"' in l:
            r = json.loads(l)
            if last is None or r["ts"] > last["ts"]:
                last = r
sys.exit(0 if last and last["status"] == "quota_exhausted" and dt.datetime.fromisoformat(last["ts"]) >= reset else 1)
PY
}
if quota_used_since_reset; then target=$(next_reset); else target=$(date -u +%s); fi
log "first attempt at $(date -u -d @"$target" +%FT%TZ)"
while :; do
  now=$(date -u +%s)
  if [ "$now" -ge "$target" ]; then
    if attempt; then log "both passes complete"; exit 0; fi
    if quota_used_since_reset; then target=$(next_reset); why="daily quota used"
    else target=$(( $(date -u +%s) + 1800 )); why="stopped without a quota 429 (errors?); retry in 30 min"; fi
    log "$why: next attempt at $(date -u -d @"$target" +%FT%TZ)"
  fi
  [ "$now" -ge "$DEADLINE" ] && { log "deadline reached without finishing"; exit 2; }
  sleep "$POLL_S"
done
