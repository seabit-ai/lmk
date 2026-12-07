#!/bin/bash
# exp11: today's lmk against Qwen4-35B-A3B, one temporary server per arm (port 1299), stopped by PID.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$X/../../..; cd "$X" || exit 1
ENGINE=$L/.engine/mlx-engine
MODEL=$(ls -d ~/.cache/huggingface/hub/models--lmstudio-community--Qwen4-35B-A3B-MLX-4bit/snapshots/*/ | tail -1)
PY="$L/.venv/bin/python"
echo "lmk $(git -C "$L" rev-parse --short HEAD) engine $(git -C "$ENGINE" rev-parse --short HEAD) model $(basename "$MODEL") $(date)" | tee raw/run.log
arm() {  # name, then the extra lines of the model: block
  name=$1; shift
  HOME_T=$(mktemp -d /tmp/lmk-exp11-XXXX); mkdir -p "$HOME_T/cache" "$HOME_T/logs"
  { echo "model:"; echo "  path: $MODEL"; for line in "$@"; do echo "  $line"; done
    printf 'listen:\n  host: 127.0.0.1\n  port: 1299\ncache:\n  dir: %s/cache\n  max_size: 20G\n' "$HOME_T"; } > "$HOME_T/config.yaml"
  echo "=== $name $(date +%T)" | tee -a raw/run.log
  LMK_HOME=$HOME_T PYTHONPATH="$ENGINE:$L" "$PY" -P -m lmk serve >"raw/serve-$name.log" 2>&1 &
  PID=$!
  up=0
  for i in $(seq 1 150); do
    curl -sf http://127.0.0.1:1299/v1/models >/dev/null 2>&1 && { up=1; break; }
    kill -0 $PID 2>/dev/null || break
    sleep 2
  done
  if [ $up = 0 ]; then
    wait $PID; echo "$name: did not come up, exit code $?" | tee -a raw/run.log
    kill $PID 2>/dev/null; return
  fi
  echo "$name: up after $((i*2))s" | tee -a raw/run.log
  LMK_HOME=$HOME_T PYTHONPATH="$ENGINE:$L" "$PY" -P -m lmk status >"raw/status-$name.txt" 2>&1
  ID=$(curl -s http://127.0.0.1:1299/v1/models | "$PY" -I -c 'import json,sys; print(json.load(sys.stdin)["data"][0]["id"])')
  "$PY" -I probe.py http://127.0.0.1:1299 "$ID" >"raw/probe-$name.jsonl" 2>"raw/probe-$name.err"
  echo "$name: probe exit $?" | tee -a raw/run.log
  kill $PID; wait $PID 2>/dev/null
}
KV="kv_cache_bits: 16"
arm default "$KV"
arm low "$KV" "reasoning_effort: low"
arm xhigh "$KV" "reasoning_effort: xhigh"
arm thinking-false "$KV" "thinking: false"
arm effort-off-bare "$KV" "reasoning_effort: off"
arm effort-off-quoted "$KV" 'reasoning_effort: "off"'
arm false-plus-low "$KV" "thinking: false" "reasoning_effort: low"
arm medium "$KV" "reasoning_effort: medium"
arm kv-auto
sed -i '' "s#$HOME#\$HOME#g" raw/*
echo "done $(date)" | tee -a raw/run.log
