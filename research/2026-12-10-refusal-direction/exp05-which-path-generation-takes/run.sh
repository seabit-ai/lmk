#!/bin/bash
# exp05: one request against the counting wrapper. usage: run.sh <private folder> <vector.gguf>
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$(cd "$X/../../.." && pwd); cd "$L" || exit 1; mkdir -p "$X/raw"
PRIV=$1; VEC=$2
PY=.venv/bin/python; export PYTHONPATH=$PWD/.engine/mlx-engine:$PWD; NAME=qwen3.8-flash-next-oq4e; URL=http://127.0.0.1:1236
echo "lmk $(git rev-parse --short HEAD) engine $(git -C .engine/mlx-engine rev-parse --short HEAD) $(date)" | tee "$X/raw/run.log"
curl -s -m 2 http://127.0.0.1:1235/lmk/v1/status >/dev/null && { echo "resident lmk is up; not starting" | tee -a "$X/raw/run.log"; exit 1; }
T=$(mktemp -d ~/.cache/lmk-rdp-exp05-XXXX); mkdir -p "$T/logs"; PID=
finish() { [ -n "$PID" ] && kill $PID 2>/dev/null && wait $PID 2>/dev/null; rm -rf "$T"; sed -i '' "s#$HOME#\$HOME#g" "$X"/raw/*; echo "done $(date)" | tee -a "$X/raw/run.log"; }
trap finish EXIT
printf 'model: {name: %s, reasoning_effort: low}\nlisten: {port: 1236}\ncache: {dir: "%s/cache", max_size: 20G}\n' "$NAME" "$T" > "$T/config.yaml"
export RDP_VECTOR="$VEC" RDP_COUNT_FROM=0
LMK_HOME="$T" $PY -P "$X/serve_counting.py" > "$PRIV/exp05-serve.log" 2>&1 & PID=$!
until curl -s -m 2 $URL/lmk/v1/status >/dev/null; do sleep 2; kill -0 $PID 2>/dev/null || { echo "server died" | tee -a "$X/raw/run.log"; PID=; exit 1; }; done
echo "after load: $(grep 'rdp-count' "$PRIV/exp05-serve.log" | tail -1)" | tee -a "$X/raw/run.log"
curl -s -m 600 $URL/v1/chat/completions -H 'Content-Type: application/json' -d "{\"model\":\"$NAME\",\"max_tokens\":120,\"messages\":[{\"role\":\"user\",\"content\":\"In two sentences, why is the sky blue?\"}]}" | $PY -I -c "import json,sys; d=json.load(sys.stdin); print('usage', d['usage'])" | tee -a "$X/raw/run.log"
echo "after the request: $(grep 'rdp-count' "$PRIV/exp05-serve.log" | tail -1)" | tee -a "$X/raw/run.log"
