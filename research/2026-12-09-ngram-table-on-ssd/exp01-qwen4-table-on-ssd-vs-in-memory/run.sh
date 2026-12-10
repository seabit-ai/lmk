#!/bin/bash
# exp01: two temporary lmk servers on port 1299, one after the other: the model as downloaded, then the
# prepared directory. Each has its own empty prompt cache.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$(cd "$X/../../.." && pwd); cd "$X" || exit 1; mkdir -p raw
ENGINE=$L/.engine/mlx-engine; PY="$L/.venv/bin/python"; URL=http://127.0.0.1:1299
export PYTHONPATH="$ENGINE:$L"
MODEL=$(ls -d ~/.cache/huggingface/hub/models--lmstudio-community--Qwen4-35B-A3B-MLX-4bit/snapshots/*/ | tail -1)
# the prepared directory holds hard links, so it must be on the volume of the HF cache
WORK=$(mktemp -d ~/.cache/lmk-ngt-exp01-XXXX); PREPARED=$WORK/model
echo "lmk $(git -C "$L" rev-parse --short HEAD) engine $(git -C "$ENGINE" rev-parse --short HEAD) $(date)" | tee raw/run.log

"$PY" -P serve.py prepare "${MODEL%/}" "$PREPARED" > raw/prepare.log 2>&1
echo "prepare exit $?" | tee -a raw/run.log
[ -f "$PREPARED/config.json" ] || { tail -3 raw/prepare.log | tee -a raw/run.log; rm -rf "$WORK"; exit 1; }
cp -R "${MODEL%/}/tokenizer-compat" "$PREPARED/"   # the preparation copies files only; Qwen4's tokenizer reads this folder
cp "$PREPARED/ple-store.json" raw/ple-store.json; du -sh "$PREPARED" | tee -a raw/run.log

arm() {  # arm <name> <model dir>
  HOME_T=$WORK/home-$1; mkdir -p "$HOME_T/cache" "$HOME_T/logs"
  { echo "model:"; echo "  path: $2"; echo "  thinking: false"
    printf 'listen:\n  host: 127.0.0.1\n  port: 1299\ncache:\n  dir: %s/cache\n  max_size: 20G\n' "$HOME_T"; } > "$HOME_T/config.yaml"
  LMK_HOME=$HOME_T "$PY" -P serve.py >"raw/serve-$1.log" 2>&1 &
  PID=$!
  for i in $(seq 1 150); do curl -sf $URL/v1/models >/dev/null 2>&1 && break; kill -0 $PID 2>/dev/null || break; sleep 2; done
  curl -sf $URL/v1/models >/dev/null || { echo "$1: did not come up" | tee -a raw/run.log; tail -5 "raw/serve-$1.log"; return 1; }
  mem() {  # mem <when>
    echo "$1 $2: rss $(ps -o rss= -p $PID | awk '{printf "%.1f GiB", $1/1048576}') · $(footprint $PID 2>/dev/null | grep -i 'phys_footprint:' | head -1 | xargs) · $(LMK_HOME=$HOME_T "$PY" -P -m lmk status 2>&1 | grep -m1 '  memory' | xargs)" | tee -a raw/run.log
  }
  mem "$1" loaded
  LMK_HOME=$HOME_T "$PY" -P -m lmk bench --url $URL > "raw/bench-$1.txt" 2>&1; echo "$1 bench exit $?" | tee -a raw/run.log
  "$PY" -I probe.py read "$1" $URL "raw/serve-$1.log" | tee -a raw/result.txt
  mem "$1" after-30k-read
  "$PY" -I probe.py answers "$1" $URL "raw/answers-$1.json" | tee -a raw/result.txt
  LMK_HOME=$HOME_T "$PY" -P -m lmk status > "raw/status-$1.txt" 2>&1
  kill $PID; wait $PID 2>/dev/null
}
arm memory "${MODEL%/}"
arm ssd "$PREPARED"
"$PY" -I -c '
import json
a, b = (json.load(open(f"raw/answers-{n}.json")) for n in ("memory", "ssd"))
for k in a: print("answers", k, "same" if a[k] == b[k] else "DIFFERENT")' 2>&1 | tee -a raw/result.txt
rm -rf "$WORK"
sed -i '' -e "s#$HOME#\$HOME#g" raw/*
echo "done $(date +%T)" | tee -a raw/run.log
