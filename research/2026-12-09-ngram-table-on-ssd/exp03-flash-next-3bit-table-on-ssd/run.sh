#!/bin/bash
# exp03: one temporary lmk on port 1299 serving Flash-Next 3-bit with its n-gram table on SSD. The resident
# lmk is stopped for the run and started again at the end: both together would not leave room.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$(cd "$X/../../.." && pwd); cd "$X" || exit 1; mkdir -p raw
ENGINE=$L/.engine/mlx-engine; PY="$L/.venv/bin/python"; URL=http://127.0.0.1:1299; LMK=~/.local/bin/lmk
export PYTHONPATH="$ENGINE:$L"
MODEL=$(ls -d ~/.cache/huggingface/hub/models--TensorFold--Qwen3.8-Flash-Next-MLX-3bit-MTP/snapshots/*/ | tail -1)
echo "lmk $(git -C "$L" rev-parse --short HEAD) engine $(git -C "$ENGINE" rev-parse --short HEAD) model $(basename "$MODEL") $(date)" | tee raw/run.log
$LMK status | grep -q "answering 0 of" && $LMK status | grep -q "waiting 0 of" || { echo "resident lmk is busy; not starting" | tee -a raw/run.log; exit 1; }
WORK=$(mktemp -d ~/.cache/lmk-ngt-exp03-XXXX); COPY=$WORK/copy; PREPARED=$WORK/model; PID=
finish() { [ -n "$PID" ] && kill $PID 2>/dev/null && wait $PID 2>/dev/null; rm -rf "$WORK"; $LMK up > raw/resident-up.txt 2>&1
           sed -i '' -e "s#$HOME#\$HOME#g" raw/*; echo "done $(date +%T)" | tee -a raw/run.log; }
trap finish EXIT
$LMK down > raw/resident-down.txt 2>&1; echo "resident down exit $?" | tee -a raw/run.log
r() { "$PY" -I residency.py "$1" "$PREPARED/ple-store.json" 2>&1 | tee -a raw/result.txt; }

"$PY" -I coldcopy.py "${MODEL%/}" "$COPY" > raw/coldcopy.log 2>&1; echo "copy exit $? $(date +%T)" | tee -a raw/run.log
"$PY" -P serve.py prepare "$COPY" "$PREPARED" > raw/prepare.log 2>&1; echo "prepare exit $?" | tee -a raw/run.log
[ -f "$PREPARED/config.json" ] || { tail -3 raw/prepare.log | tee -a raw/run.log; exit 1; }
[ -d "$COPY/tokenizer-compat" ] && cp -R "$COPY/tokenizer-compat" "$PREPARED/"
"$PY" -I -c 'import json,sys; m=json.load(open(sys.argv[1])); m["shards"]=m["shards"][:2]; print(json.dumps(m)[:1500])' "$PREPARED/ple-store.json" > raw/ple-store-head.json
r "before load"

HOME_T=$WORK/home; mkdir -p "$HOME_T/cache" "$HOME_T/logs"
{ echo "model:"; echo "  path: $PREPARED"; echo "  thinking: false"
  printf 'listen:\n  host: 127.0.0.1\n  port: 1299\ncache:\n  dir: %s/cache\n  max_size: 20G\n' "$HOME_T"; } > "$HOME_T/config.yaml"
LMK_HOME=$HOME_T "$PY" -P serve.py >raw/serve.log 2>&1 &
PID=$!
for i in $(seq 1 600); do curl -sf $URL/v1/models >/dev/null 2>&1 && break; kill -0 $PID 2>/dev/null || break; sleep 2; done
curl -sf $URL/v1/models >/dev/null || { echo "did not come up $(date +%T)" | tee -a raw/run.log; tail -8 raw/serve.log | cut -c1-600 | tee -a raw/run.log; exit 1; }
echo "up $(date +%T)" | tee -a raw/run.log
mem() { echo "$1: rss $(ps -o rss= -p $PID | awk '{printf "%.1f GiB", $1/1048576}') · $(footprint $PID 2>/dev/null | grep -i 'phys_footprint:' | head -1 | xargs) · $(LMK_HOME=$HOME_T "$PY" -P -m lmk status 2>&1 | grep -m1 '  memory' | xargs)" | tee -a raw/run.log; }
mem loaded; r "after load"
LMK_HOME=$HOME_T "$PY" -P -m lmk bench --url $URL > raw/bench.txt 2>&1; echo "bench exit $? $(date +%T)" | tee -a raw/run.log
mem after-bench
"$PY" -I probe.py read-A coding $URL raw/serve.log 2>&1 | tee -a raw/result.txt; r "after read A"
"$PY" -I probe.py read-B careful $URL raw/serve.log 2>&1 | tee -a raw/result.txt; r "after read B"
mem after-reads
"$PY" -I answers.py answers flash-next $URL raw/answers.json 2>&1 | tee -a raw/result.txt
ID=$(curl -s $URL/v1/models | "$PY" -I -c 'import json,sys; print(json.load(sys.stdin)["data"][0]["id"])')
echo "tasks: $("$PY" -I "$L/research/2026-12-07-qwen4-spike/exp12-listing-gate/tasks.py" $URL "$ID" 5 raw/tasks 2>raw/tasks.err)" | tee -a raw/run.log
mem after-tasks
LMK_HOME=$HOME_T "$PY" -P -m lmk status > raw/status.txt 2>&1
