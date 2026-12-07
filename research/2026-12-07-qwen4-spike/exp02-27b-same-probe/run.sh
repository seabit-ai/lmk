#!/bin/bash
# exp02: exp01's spike.py with one effort level changed (see README), on Qwen3.8-27B 4-bit. ENGINE and VENV as in exp01's run.sh.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
: "${ENGINE:?path to the upstream engine tree}" "${VENV:?path to its venv}"
MODEL="${MODEL:-$HOME/.cache/huggingface/hub/models--lmstudio-community--Qwen3.8-27B-MLX-4bit/snapshots/6067b15cf581666a4aecf6af3afaba4bb5efc20c}"
mkdir -p "$HERE/raw"
PYTHONPATH="$ENGINE" "$VENV/bin/python" -P "$HERE/spike.py" "$MODEL" > "$HERE/raw/result.jsonl" 2> "$HERE/raw/stderr.log"
echo "exit=$?" | tee -a "$HERE/raw/result.jsonl"
