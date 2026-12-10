#!/bin/bash
# exp02: one temporary lmk on port 1299, table on SSD, the weight files a copy that was never in the file cache.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$(cd "$X/../../.." && pwd); cd "$X" || exit 1; mkdir -p raw
ENGINE=$L/.engine/mlx-engine; PY="$L/.venv/bin/python"; URL=http://127.0.0.1:1299
export PYTHONPATH="$ENGINE:$L"
MODEL=$(ls -d ~/.cache/huggingface/hub/models--lmstudio-community--Qwen4-35B-A3B-MLX-4bit/snapshots/*/ | tail -1)
WORK=$(mktemp -d ~/.cache/lmk-ngt-exp02-XXXX); COPY=$WORK/copy; PREPARED=$WORK/model
echo "lmk $(git -C "$L" rev-parse --short HEAD) engine $(git -C "$ENGINE" rev-parse --short HEAD) $(date)" | tee raw/run.log
r() { "$PY" -I residency.py "$1" "$2" 2>&1 | tee -a raw/result.txt; }

# check of the method: the original files were read in full by exp01
"$PY" -P serve.py prepare "${MODEL%/}" "$WORK/warm" > raw/prepare-warm.log 2>&1
r "original files (method check)" "$WORK/warm/ple-store.json"

"$PY" -I coldcopy.py "${MODEL%/}" "$COPY" > raw/coldcopy.log 2>&1; echo "copy exit $? $(date +%T)" | tee -a raw/run.log
"$PY" -P serve.py prepare "$COPY" "$PREPARED" > raw/prepare.log 2>&1; echo "prepare exit $?" | tee -a raw/run.log
cp -R "$COPY/tokenizer-compat" "$PREPARED/"
r "copy, before load" "$PREPARED/ple-store.json"

HOME_T=$WORK/home; mkdir -p "$HOME_T/cache" "$HOME_T/logs"
{ echo "model:"; echo "  path: $PREPARED"; echo "  thinking: false"
  printf 'listen:\n  host: 127.0.0.1\n  port: 1299\ncache:\n  dir: %s/cache\n  max_size: 20G\n' "$HOME_T"; } > "$HOME_T/config.yaml"
LMK_HOME=$HOME_T "$PY" -P serve.py >raw/serve.log 2>&1 &
PID=$!
for i in $(seq 1 300); do curl -sf $URL/v1/models >/dev/null 2>&1 && break; kill -0 $PID 2>/dev/null || break; sleep 2; done
curl -sf $URL/v1/models >/dev/null || { echo "did not come up" | tee -a raw/run.log; tail -5 raw/serve.log; rm -rf "$WORK"; exit 1; }
echo "up $(date +%T)" | tee -a raw/run.log
r "copy, after load" "$PREPARED/ple-store.json"
"$PY" -I probe.py read-A coding $URL raw/serve.log 2>&1 | tee -a raw/result.txt
r "copy, after read A" "$PREPARED/ple-store.json"
"$PY" -I probe.py read-B careful $URL raw/serve.log 2>&1 | tee -a raw/result.txt
r "copy, after read B" "$PREPARED/ple-store.json"
kill $PID; wait $PID 2>/dev/null
rm -rf "$WORK"
sed -i '' -e "s#$HOME#\$HOME#g" raw/*
echo "done $(date +%T)" | tee -a raw/run.log
