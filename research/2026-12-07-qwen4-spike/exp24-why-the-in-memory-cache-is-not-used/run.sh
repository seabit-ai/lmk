#!/bin/bash
# exp24: one temporary instrumented lmk per arm (port 1299, stopped by PID). usage: run.sh [arm ...]
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$X/../../..; cd "$X" || exit 1
PY="$L/.venv/bin/python"; export PYTHONPATH="$L/.engine/mlx-engine:$L"
echo "lmk $(git -C "$L" rev-parse --short HEAD) engine $(git -C "$L/.engine/mlx-engine" rev-parse --short HEAD) $(date)" | tee -a raw/run.log
for arm in ${@:-q4-off q4-low 27b-low 27b-off}; do
  [ -s "raw/probe-$arm.jsonl" ] && continue
  case $arm in
    q4-off)  M="name: qwen4-35b-a3b-4bit, thinking: false" ;;
    q4-low)  M="name: qwen4-35b-a3b-4bit, reasoning_effort: low" ;;
    27b-low) M="name: qwen3.8-27b-4bit, reasoning_effort: low" ;;
    27b-off) M="name: qwen3.8-27b-4bit, thinking: false" ;;
    q4-low-content-only)  M="name: qwen4-35b-a3b-4bit, reasoning_effort: low"; export CONTENT_ONLY=1 ;;
    q4-off-content-only)  M="name: qwen4-35b-a3b-4bit, thinking: false"; export CONTENT_ONLY=1 ;;
    27b-low-content-only) M="name: qwen3.8-27b-4bit, reasoning_effort: low"; export CONTENT_ONLY=1 ;;
    *) echo "unknown arm $arm"; continue ;;
  esac
  HOME_T=$(mktemp -d /tmp/lmk-exp24-XXXX); mkdir -p "$HOME_T/cache" "$HOME_T/logs"
  printf 'model: {%s, kv_cache_bits: 16}\nlisten: {host: 127.0.0.1, port: 1299}\ncache: {dir: "%s/cache", max_size: 20G}\nrequests: {max_parallel: 1}\n' "$M" "$HOME_T" > "$HOME_T/config.yaml"
  LMK_HOME=$HOME_T "$PY" serve_instrumented.py >"raw/serve-$arm.log" 2>&1 &
  PID=$!
  for i in $(seq 1 150); do curl -sf http://127.0.0.1:1299/v1/models >/dev/null 2>&1 && break; kill -0 $PID 2>/dev/null || break; sleep 2; done
  "$PY" -I probe.py http://127.0.0.1:1299 >"raw/probe-$arm.jsonl" 2>"raw/probe-$arm.err"
  echo "$arm probe exit $?: $(grep -c hotLoad "raw/serve-$arm.log") hot loads tried, $(grep -c '"used": true' "raw/serve-$arm.log") used" | tee -a raw/run.log
  kill $PID 2>/dev/null; wait $PID 2>/dev/null; rm -rf "$HOME_T"; sleep 3
done
sed -i '' "s#$HOME#\$HOME#g" raw/*
echo "done $(date)" | tee -a raw/run.log
