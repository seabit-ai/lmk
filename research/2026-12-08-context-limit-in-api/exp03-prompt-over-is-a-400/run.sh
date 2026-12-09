#!/bin/bash
# exp03 (exp02 with the refusal in lmk): a temporary lmk on port 1299 (stopped by PID) whose engine believes the GPU working set is 18.5 GiB:
# 14.95 GiB of model (exp01's fit line) + 3 GiB reserve leaves about 0.5 GiB, a context of a few thousand tokens.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$X/../../..; cd "$X" || exit 1
PY="$L/.venv/bin/python"
export PYTHONPATH="$L/.engine/mlx-engine:$L" EXP02_WORKING_SET_GIB=18.5
HOME_T=$(mktemp -d /tmp/lmk-ctx-XXXX); mkdir -p "$HOME_T/cache" "$HOME_T/logs"
printf 'model: {name: qwen3.8-27b-4bit, thinking: false, kv_cache_bits: 16}\nlisten: {host: 127.0.0.1, port: 1299}\ncache: {dir: "%s/cache", max_size: 20G}\nrequests: {max_parallel: 1}\n' "$HOME_T" > "$HOME_T/config.yaml"
echo "lmk $(git -C "$L" rev-parse --short HEAD) engine $(cut -c1-7 "$L/ENGINE_COMMIT") $(date)" | tee raw/run.log
LMK_HOME=$HOME_T "$PY" -P serve_small_fit.py >raw/serve.log 2>&1 &
PID=$!
for i in $(seq 1 150); do curl -sf http://127.0.0.1:1299/v1/models >/dev/null 2>&1 && break; kill -0 $PID 2>/dev/null || break; sleep 2; done
ID=$(curl -s http://127.0.0.1:1299/v1/models | "$PY" -I -c 'import json,sys; print(json.load(sys.stdin)["data"][0]["id"])')
curl -s http://127.0.0.1:1299/lmk/v1/status | "$PY" -I -c 'import json,sys; m=json.load(sys.stdin)["model"]; print("context in use", m["context_length"], "requested", m["requested_context_length"])' | tee -a raw/run.log
"$PY" -I probe.py http://127.0.0.1:1299 "$ID" >raw/probe.jsonl 2>raw/probe.err
echo "probe exit $? $(date +%T)" | tee -a raw/run.log
kill $PID; wait $PID 2>/dev/null; rm -rf "$HOME_T"
sed -i '' "s#$HOME#\$HOME#g" raw/*
