#!/bin/bash
# exp07 (exp06 with the fixed engine): one process loads Qwen4 next to the resident service (about 32 GB more), no temporary server to stop.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$X/../../..; cd "$X" || exit 1
export PYTHONPATH="$L/.engine/mlx-engine:$L"
echo "lmk $(git -C "$L" rev-parse --short HEAD) engine $(git -C "$L/.engine/mlx-engine" rev-parse --short HEAD) $(date)" | tee raw/run.log
"$L/.venv/bin/python" -P probe.py > raw/result.txt 2> raw/stderr.log
echo "exit $? $(date +%T)" | tee -a raw/run.log
sed -i '' "s#$HOME#\$HOME#g" raw/*
