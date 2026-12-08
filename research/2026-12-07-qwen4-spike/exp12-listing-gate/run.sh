#!/bin/bash
# exp12: the listing gate on Qwen4-35B-A3B. Part 1: integration tests, thinking on and off. Part 2: per effort arm,
# a temporary lmk (port 1299, stopped by PID) → the agent tasks (5 rounds, default sampling) and lmk bench.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$X/../../..; cd "$X" || exit 1
ENGINE=$L/.engine/mlx-engine
MODEL=$(ls -d ~/.cache/huggingface/hub/models--lmstudio-community--Qwen4-35B-A3B-MLX-4bit/snapshots/*/ | tail -1)
PY="$L/.venv/bin/python"
export PYTHONPATH="$ENGINE:$L"
echo "lmk $(git -C "$L" rev-parse --short HEAD) engine $(git -C "$ENGINE" rev-parse --short HEAD) $(date)" | tee raw/run.log
( cd "$L" && LMK_ITEST=1 LMK_ITEST_MODEL="$MODEL" "$PY" -m pytest -q tests -m itest -rfEs > "$X/raw/itest-thinking-default.txt" 2>&1 )
echo "itest default: $(tail -1 raw/itest-thinking-default.txt)" | tee -a raw/run.log
( cd "$L" && LMK_ITEST=1 LMK_ITEST_MODEL="$MODEL" LMK_ITEST_THINKING=off "$PY" -m pytest -q tests -m itest -rfEs > "$X/raw/itest-thinking-off.txt" 2>&1 )
echo "itest off: $(tail -1 raw/itest-thinking-off.txt)" | tee -a raw/run.log
arm() {
  name=$1; shift
  HOME_T=$(mktemp -d /tmp/lmk-exp12-XXXX); mkdir -p "$HOME_T/cache" "$HOME_T/logs"
  { echo "model:"; echo "  path: $MODEL"; echo "  kv_cache_bits: 16"; for line in "$@"; do echo "  $line"; done
    printf 'listen:\n  host: 127.0.0.1\n  port: 1299\ncache:\n  dir: %s/cache\n  max_size: 20G\n' "$HOME_T"; } > "$HOME_T/config.yaml"
  LMK_HOME=$HOME_T "$PY" -P -m lmk serve >"raw/serve-$name.log" 2>&1 &
  PID=$!
  for i in $(seq 1 150); do curl -sf http://127.0.0.1:1299/v1/models >/dev/null 2>&1 && break; kill -0 $PID 2>/dev/null || break; sleep 2; done
  curl -sf http://127.0.0.1:1299/v1/models >/dev/null || { echo "$name: did not come up" | tee -a raw/run.log; return; }
  ID=$(curl -s http://127.0.0.1:1299/v1/models | "$PY" -I -c 'import json,sys; print(json.load(sys.stdin)["data"][0]["id"])')
  echo "$name tasks: $("$PY" -I tasks.py http://127.0.0.1:1299 "$ID" 5 "raw/tasks-$name" 2>"raw/tasks-$name.err")" | tee -a raw/run.log
  LMK_HOME=$HOME_T "$PY" -P -m lmk bench --url http://127.0.0.1:1299 --seed 20261207 >"raw/bench-$name.txt" 2>&1
  echo "$name bench exit $?" | tee -a raw/run.log
  LMK_HOME=$HOME_T "$PY" -P -m lmk status >"raw/status-$name.txt" 2>&1
  kill $PID; wait $PID 2>/dev/null
}
arm default
arm low "reasoning_effort: low"
arm xhigh "reasoning_effort: xhigh"
arm off "thinking: false"
sed -i '' "s#$HOME#\$HOME#g" raw/*
echo "done $(date)" | tee -a raw/run.log
