#!/bin/bash
# exp07: run from the lmk checkout with its .venv (engine pin c720f1e). mlx-vlm only; no engine on the path.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
MODEL="${MODEL:-$HOME/.cache/huggingface/hub/models--lmstudio-community--Qwen4-35B-A3B-MLX-4bit/snapshots/6a3a6ed7b4200b658fb10b690d869272e93cb598}"
mkdir -p "$HERE/raw"
env -u PYTHONPATH "$HERE/../../../.venv/bin/python" -P "$HERE/bisect.py" "$MODEL" > "$HERE/raw/result.jsonl" 2> "$HERE/raw/stderr.log"
echo "exit=$?" | tee -a "$HERE/raw/result.jsonl"
