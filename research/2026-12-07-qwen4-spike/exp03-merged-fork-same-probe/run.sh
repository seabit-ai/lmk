#!/bin/bash
# exp03: exp01's spike.py, unchanged, with ENGINE = our fork at 6681160 (merged with upstream bfe8e16).
#
# Needs, outside this repo (built once, by hand):
#   ENGINE  a tree of lmstudio-ai/mlx-engine at bfe8e16:
#             git -C .engine/mlx-engine fetch upstream
#             mkdir -p "$ENGINE" && git -C .engine/mlx-engine archive bfe8e16 | tar -x -C "$ENGINE"
#   VENV    python3.11 -m venv "$VENV" && "$VENV/bin/pip" install -r "$ENGINE/requirements.txt"
#   the model: hf download lmstudio-community/Qwen4-35B-A3B-MLX-4bit --revision 6a3a6ed7b4200b658fb10b690d869272e93cb598
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
: "${ENGINE:?path to the upstream engine tree}" "${VENV:?path to its venv}"
MODEL="${MODEL:-$HOME/.cache/huggingface/hub/models--lmstudio-community--Qwen4-35B-A3B-MLX-4bit/snapshots/6a3a6ed7b4200b658fb10b690d869272e93cb598}"
mkdir -p "$HERE/raw"
"$VENV/bin/pip" freeze 2>/dev/null | grep -i -E "^(mlx|transformers|tokenizers|huggingface)" > "$HERE/raw/versions.txt"
PYTHONPATH="$ENGINE" "$VENV/bin/python" -P "$HERE/../exp01-upstream-engine-standalone/spike.py" "$MODEL" > "$HERE/raw/result.jsonl" 2> "$HERE/raw/stderr.log"
echo "exit=$?" | tee -a "$HERE/raw/result.jsonl"
