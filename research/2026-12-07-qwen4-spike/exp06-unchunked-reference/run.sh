#!/bin/bash
# exp06: exp05's probe at chunks 8192 / 4096 / 2048, Qwen4-35B-A3B only. ENGINE = fork at c720f1e; VENV as exp01.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
: "${ENGINE:?path to the engine tree}" "${VENV:?path to its venv}"
MODEL="$HOME/.cache/huggingface/hub/models--lmstudio-community--Qwen4-35B-A3B-MLX-4bit/snapshots/6a3a6ed7b4200b658fb10b690d869272e93cb598"
mkdir -p "$HERE/raw"
for chunk in 8192 4096 2048; do
  PYTHONPATH="$ENGINE" "$VENV/bin/python" -P "$HERE/../exp05-first-token-vs-prefill-chunk/probe.py" "$MODEL" "$chunk" >> "$HERE/raw/qwen4-35b-a3b.jsonl" 2>> "$HERE/raw/qwen4-35b-a3b.stderr.log"
done
python3 -I "$HERE/compare8192.py" "$HERE/raw" | tee "$HERE/raw/compare.txt"
grep "prefill plan" "$HERE/raw/qwen4-35b-a3b.stderr.log" | tee -a "$HERE/raw/compare.txt"
