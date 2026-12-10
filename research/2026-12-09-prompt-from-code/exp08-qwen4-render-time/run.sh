#!/bin/bash
# exp08: tokenizer only, no model loaded.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$X/../../..; cd "$X" || exit 1
export PYTHONPATH="$L/.engine/mlx-engine:$L"
echo "lmk $(git -C "$L" rev-parse --short HEAD) $(date)" | tee raw/run.log
"$L/.venv/bin/python" -P probe.py > raw/result.txt 2> raw/stderr.log
echo "exit $? $(date +%T)" | tee -a raw/run.log
sed -i '' "s#$HOME#\$HOME#g" raw/*
