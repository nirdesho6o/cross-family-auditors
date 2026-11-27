#!/usr/bin/env bash
# Resume gemini-3.5-flash once per day after the free-tier daily quota resets (20 requests/day/model;
# reset ~08:00 UTC per Google's retryDelay). Run 1 (results/raw.jsonl) is finished first, then the
# replicate pass (results/raw_rep2.jsonl, --replicate 2). Each daily run stops cleanly on the
# daily-quota 429 and resumes from the cache. Exits when both passes have 44/44 done, or after MAX_DAYS.
set -u
cd "$(dirname "$0")/.."
M=gemini-3.5-flash; MAX_DAYS=${1:-8}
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
for day in $(seq 1 "$MAX_DAYS"); do
  # sleep until 08:10 UTC (10 min after the observed reset)
  now=$(date -u +%s); next=$(date -u -d "today 08:10" +%s); [ "$now" -ge "$next" ] && next=$(date -u -d "tomorrow 08:10" +%s)
  echo "$(date -u +%FT%TZ) day $day: sleeping until $(date -u -d @$next +%FT%TZ)"; sleep $((next - now))
  r1=$(done_count results/raw.jsonl 1)
  if [ "$r1" -lt 44 ]; then
    echo "$(date -u +%FT%TZ) run 1: $r1/44 done, resuming"
    python3 -u -m auditors.run --models $M --benchmark bfcl >> results/run_bfcl_gemini35_daily.log 2>&1
    r1=$(done_count results/raw.jsonl 1); echo "$(date -u +%FT%TZ) run 1 now $r1/44"
  fi
  if [ "$r1" -ge 44 ]; then
    # never write raw_rep2.jsonl while another model's replicate pass is still writing it
    while pgrep -af "auditors.run" | grep "raw_rep2" | grep -v -- "$M" > /dev/null; do sleep 300; done
    r2=$(done_count results/raw_rep2.jsonl 2)
    if [ "$r2" -lt 44 ]; then
      echo "$(date -u +%FT%TZ) replicate 2: $r2/44 done, resuming"
      python3 -u -m auditors.run --models $M --benchmark bfcl --replicate 2 --raw results/raw_rep2.jsonl >> results/run_bfcl_gemini35_rep2_daily.log 2>&1
      r2=$(done_count results/raw_rep2.jsonl 2); echo "$(date -u +%FT%TZ) replicate 2 now $r2/44"
    fi
    [ "$r2" -ge 44 ] && { echo "$(date -u +%FT%TZ) both passes complete"; exit 0; }
  fi
done
echo "$(date -u +%FT%TZ) stopped after $MAX_DAYS days without finishing"
