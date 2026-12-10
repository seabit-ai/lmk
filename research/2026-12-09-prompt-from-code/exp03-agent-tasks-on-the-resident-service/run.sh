#!/bin/bash
# exp03: the three agent tasks against the resident service after the branch is deployed.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$X/../../..; cd "$X" || exit 1
PY="$L/.venv/bin/python"; URL=http://127.0.0.1:1235
echo "lmk $(git -C "$L" rev-parse --short HEAD) $(date)" | tee raw/run.log
~/.local/bin/lmk status > raw/status-before.txt 2>&1
grep -h '"LmkPromptRenderer"' ~/.lmk/logs/lmk.jsonl | tail -1 | tee -a raw/run.log
ID=$(curl -s $URL/v1/models | "$PY" -I -c 'import json,sys; print(json.load(sys.stdin)["data"][0]["id"])')
echo "tasks: $("$PY" -I "$L/research/2026-12-07-qwen4-spike/exp12-listing-gate/tasks.py" $URL "$ID" 5 raw/tasks 2>raw/tasks.err)" | tee -a raw/run.log
~/.local/bin/lmk status > raw/status-after.txt 2>&1
sed -i '' "s#$HOME#\$HOME#g" raw/*
