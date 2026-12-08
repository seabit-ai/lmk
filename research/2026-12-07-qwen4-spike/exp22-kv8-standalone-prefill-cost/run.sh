#!/bin/bash
# exp22: one process per arm and length. usage: run.sh [length ...] (default 4000 32000 128000)
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$X/../../..; cd "$X" || exit 1
MODEL=$(ls -d ~/.cache/huggingface/hub/models--lmstudio-community--Qwen4-35B-A3B-MLX-4bit/snapshots/* | head -1)
echo "lmk $(git -C "$L" rev-parse --short HEAD) mlx-vlm $("$L/.venv/bin/python" -c 'import mlx_vlm;print(mlx_vlm.__version__)') $(date)" | tee -a raw/run.log
for n in ${@:-4000 32000 128000}; do
  for arm in kv16 kv8; do
    [ -s "raw/$arm-$n.json" ] && continue
    "$L/.venv/bin/python" -I probe.py "$MODEL" $arm $n > "raw/$arm-$n.json" 2> "raw/$arm-$n.err"
    echo "$arm $n exit $?: $(cut -c1-230 "raw/$arm-$n.json")" | tee -a raw/run.log
  done
done
sed -i '' "s#$HOME#\$HOME#g" raw/*
echo "done $(date)" | tee -a raw/run.log
