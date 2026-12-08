#!/bin/bash
# exp20: one process per arm. usage: run.sh [arm ...]; arm = nodraft | <bf16|4bit>-b<block, 0 = as configured>
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$X/../../..; cd "$X" || exit 1
MODEL=$(ls -d ~/.cache/huggingface/hub/models--lmstudio-community--Qwen4-35B-A3B-MLX-4bit/snapshots/* | head -1)
echo "lmk $(git -C "$L" rev-parse --short HEAD) mlx-vlm $("$L/.venv/bin/python" -c 'import mlx_vlm;print(mlx_vlm.__version__)') $(date)" | tee -a raw/run.log
for a in ${@:-nodraft bf16-b0 bf16-b3 bf16-b4 bf16-b6 4bit-b0 4bit-b4}; do
  [ -s "raw/$a.jsonl" ] && continue
  if [ "$a" = nodraft ]; then head=-; block=0; else head=~/.cache/lmk-research/qwen4-35b-a3b-mtp-${a%%-*}; block=${a##*-b}; fi
  "$L/.venv/bin/python" -I probe.py "$MODEL" "$head" "$block" > "raw/$a.jsonl" 2> "raw/$a.err"
  echo "$a exit $?: $(wc -l < "raw/$a.jsonl") lines" | tee -a raw/run.log
done
sed -i '' "s#$HOME#\$HOME#g" raw/*
echo "done $(date)" | tee -a raw/run.log
