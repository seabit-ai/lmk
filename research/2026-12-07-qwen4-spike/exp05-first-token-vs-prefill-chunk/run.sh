#!/bin/bash
# exp05: first-token distribution at prefill chunk 2048 / 1024 / 512, Qwen4-35B-A3B and Qwen3.8-27B.
# ENGINE = our fork at c720f1e; VENV as in exp01's run.sh.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
: "${ENGINE:?path to the engine tree}" "${VENV:?path to its venv}"
HUB="$HOME/.cache/huggingface/hub"
mkdir -p "$HERE/raw"
for pair in "qwen4-35b-a3b $HUB/models--lmstudio-community--Qwen4-35B-A3B-MLX-4bit/snapshots/6a3a6ed7b4200b658fb10b690d869272e93cb598" \
            "qwen3.8-27b $HUB/models--lmstudio-community--Qwen3.8-27B-MLX-4bit/snapshots/6067b15cf581666a4aecf6af3afaba4bb5efc20c"; do
  name="${pair%% *}"; model="${pair#* }"
  for chunk in 2048 1024 512; do
    PYTHONPATH="$ENGINE" "$VENV/bin/python" -P "$HERE/probe.py" "$model" "$chunk" >> "$HERE/raw/$name.jsonl" 2>> "$HERE/raw/$name.stderr.log" \
      || echo "{\"chunk\": $chunk, \"failed\": true}" >> "$HERE/raw/$name.jsonl"
  done
done
python3 -I "$HERE/compare.py" "$HERE/raw" | tee "$HERE/raw/compare.txt"
