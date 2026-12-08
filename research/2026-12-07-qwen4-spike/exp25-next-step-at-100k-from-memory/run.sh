#!/bin/bash
# exp25: one temporary lmk per arm (port 1299, stopped by PID), probe.py at 100k tokens. usage: run.sh [arm ...]
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$X/../../..; cd "$X" || exit 1
PY="$L/.venv/bin/python"; export PYTHONPATH="$L/.engine/mlx-engine:$L"
MODEL=$(ls -d ~/.cache/huggingface/hub/models--lmstudio-community--Qwen4-35B-A3B-MLX-4bit/snapshots/*/ | tail -1)
echo "lmk $(git -C "$L" rev-parse --short HEAD) engine $(git -C "$L/.engine/mlx-engine" rev-parse --short HEAD) $(date)" | tee -a raw/run.log
for arm in ${@:-off high-content-only high-with-reasoning}; do
  [ -s "raw/probe-$arm.jsonl" ] && continue
  EXTRA=""; unset RETURN_REASONING
  case $arm in
    off) EXTRA="  thinking: false\n" ;;
    high-content-only) ;;
    high-with-reasoning) export RETURN_REASONING=1 ;;
    *) echo "unknown arm $arm"; continue ;;
  esac
  HOME_T=$(mktemp -d /tmp/lmk-exp25-XXXX); mkdir -p "$HOME_T/cache" "$HOME_T/logs"
  printf "model:\n  path: %s\n  kv_cache_bits: 16\n${EXTRA}listen:\n  host: 127.0.0.1\n  port: 1299\ncache:\n  dir: %s/cache\n  max_size: 200G\nrequests:\n  max_parallel: 1\n" "$MODEL" "$HOME_T" > "$HOME_T/config.yaml"
  LMK_HOME=$HOME_T "$PY" -P -m lmk serve >"raw/serve-$arm.log" 2>&1 &
  PID=$!
  for i in $(seq 1 150); do curl -sf http://127.0.0.1:1299/v1/models >/dev/null 2>&1 && break; kill -0 $PID 2>/dev/null || break; sleep 2; done
  ID=$(curl -s http://127.0.0.1:1299/v1/models | "$PY" -I -c 'import json,sys; print(json.load(sys.stdin)["data"][0]["id"])')
  "$PY" -I probe.py http://127.0.0.1:1299 "$ID" 100000 >"raw/probe-$arm.jsonl" 2>"raw/probe-$arm.err"
  echo "$arm probe exit $? $(date +%T)" | tee -a raw/run.log
  kill $PID; wait $PID 2>/dev/null; grep LmkChatDone "raw/serve-$arm.log" > "raw/done-lines-$arm.jsonl"; rm -rf "$HOME_T"; sleep 3
done
sed -i '' "s#$HOME#\$HOME#g" raw/*
echo "done $(date)" | tee -a raw/run.log
