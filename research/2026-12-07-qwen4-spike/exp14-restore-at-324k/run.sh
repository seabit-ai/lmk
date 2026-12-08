#!/bin/bash
# exp14: one temporary lmk (port 1299, stopped by PID), then probe.py at 30k / 100k / 300k tokens.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$X/../../..; cd "$X" || exit 1
ENGINE=$L/.engine/mlx-engine; PY="$L/.venv/bin/python"; export PYTHONPATH="$ENGINE:$L"
MODEL=$(ls -d ~/.cache/huggingface/hub/models--lmstudio-community--Qwen4-35B-A3B-MLX-4bit/snapshots/*/ | tail -1)
echo "lmk $(git -C "$L" rev-parse --short HEAD) engine $(git -C "$ENGINE" rev-parse --short HEAD) $(date)" | tee raw/run.log
HOME_T=$(mktemp -d /tmp/lmk-exp14-XXXX); mkdir -p "$HOME_T/cache" "$HOME_T/logs"
printf 'model:\n  path: %s\n  kv_cache_bits: 16\nlisten:\n  host: 127.0.0.1\n  port: 1299\ncache:\n  dir: %s/cache\n  max_size: 200G\nrequests:\n  max_parallel: 1\n  max_queue: 4\n  max_wait_seconds: 600\n' "$MODEL" "$HOME_T" > "$HOME_T/config.yaml"
LMK_HOME=$HOME_T "$PY" -P -m lmk serve >raw/serve.log 2>&1 &
PID=$!
for i in $(seq 1 150); do curl -sf http://127.0.0.1:1299/v1/models >/dev/null 2>&1 && break; kill -0 $PID 2>/dev/null || break; sleep 2; done
ID=$(curl -s http://127.0.0.1:1299/v1/models | "$PY" -I -c 'import json,sys; print(json.load(sys.stdin)["data"][0]["id"])')
for size in ${SIZES:-300000}; do
  "$PY" -I probe.py http://127.0.0.1:1299 "$ID" $size >>raw/probe.jsonl 2>>raw/probe.err
  LMK_HOME=$HOME_T "$PY" -P -m lmk status >"raw/status-after-$size.txt" 2>&1
  echo "$size done $(date +%T): $(grep memory raw/status-after-$size.txt)" | tee -a raw/run.log
done
kill $PID; wait $PID 2>/dev/null
du -sh "$HOME_T/cache" | tee -a raw/run.log; grep LmkChatDone raw/serve.log > raw/done-lines.jsonl
sed -i '' "s#$HOME#\$HOME#g" raw/*
rm -rf "$HOME_T"
echo "done $(date)" | tee -a raw/run.log
