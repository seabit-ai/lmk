#!/bin/bash
# exp04: 64 GiB pinned, so 32 GB are left for everything; one temporary lmk on port 1299 with Qwen4's table on
# SSD (lmk's own code, model.ngram_table: ssd). The resident lmk is stopped for the run and started again.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$(cd "$X/../../.." && pwd); cd "$X" || exit 1; mkdir -p raw
ENGINE=$L/.engine/mlx-engine; PY="$L/.venv/bin/python"; URL=http://127.0.0.1:1299; LMK=~/.local/bin/lmk
export PYTHONPATH="$ENGINE:$L"
MODEL=$(ls -d ~/.cache/huggingface/hub/models--lmstudio-community--Qwen4-35B-A3B-MLX-4bit/snapshots/*/ | tail -1)
echo "lmk $(git -C "$L" rev-parse --short HEAD) engine $(git -C "$ENGINE" rev-parse --short HEAD) $(date)" | tee raw/run.log
$LMK status | grep -q "answering 0 of" && $LMK status | grep -q "waiting 0 of" || { echo "resident lmk is busy; not starting" | tee -a raw/run.log; exit 1; }
WORK=$(mktemp -d ~/.cache/lmk-ngt-exp04-XXXX); COPY=$WORK/copy; PID=; BALLAST=
finish() { [ -n "$PID" ] && kill $PID 2>/dev/null && wait $PID 2>/dev/null; [ -n "$BALLAST" ] && kill $BALLAST 2>/dev/null
           rm -rf "$WORK"; $LMK up > raw/resident-up.txt 2>&1
           sed -i '' -e "s#$HOME#\$HOME#g" raw/*; echo "done $(date +%T)" | tee -a raw/run.log; }
trap finish EXIT
$LMK down > raw/resident-down.txt 2>&1; echo "resident down exit $?" | tee -a raw/run.log
"$PY" -I coldcopy.py "${MODEL%/}" "$COPY" > raw/coldcopy.log 2>&1; echo "copy exit $? $(date +%T)" | tee -a raw/run.log
"$PY" -I ballast.py 64 > raw/ballast.log 2>&1 &
BALLAST=$!
for i in $(seq 1 60); do grep -q pinned raw/ballast.log && break; kill -0 $BALLAST 2>/dev/null || break; sleep 1; done
grep -q pinned raw/ballast.log || { echo "ballast failed: $(cat raw/ballast.log | tail -1)" | tee -a raw/run.log; exit 1; }
vm() { echo "$1: $(memory_pressure 2>/dev/null | grep -i 'free percentage' | xargs) · $(vm_stat | awk '/Pages free|File-backed|Pages wired|occupied by compressor|Swapouts/ {gsub(/\./,"",$NF); printf "%s %.1f GiB · ", $1" "$2, $NF*16384/2^30}') swap $(sysctl -n vm.swapusage | cut -d' ' -f4-6)" | tee -a raw/run.log; }
vm "ballast pinned"

HOME_T=$WORK/home; mkdir -p "$HOME_T/cache" "$HOME_T/logs"
{ echo "model:"; echo "  path: $COPY"; echo "  thinking: false"; echo "  ngram_table: ssd"; echo "  context_length: 65536"
  printf 'listen:\n  host: 127.0.0.1\n  port: 1299\ncache:\n  dir: %s/cache\n  max_size: 20G\n' "$HOME_T"; } > "$HOME_T/config.yaml"
LMK_HOME=$HOME_T "$PY" -P -m lmk serve >raw/serve.log 2>&1 &
PID=$!
for i in $(seq 1 300); do curl -sf $URL/v1/models >/dev/null 2>&1 && break; kill -0 $PID 2>/dev/null || break; sleep 2; done
curl -sf $URL/v1/models >/dev/null || { echo "did not come up" | tee -a raw/run.log; tail -5 raw/serve.log | cut -c1-500; exit 1; }
echo "up $(date +%T)" | tee -a raw/run.log
MANIFEST=$HOME_T/model-view/ngram-table.json
r() { "$PY" -I residency.py "$1" "$MANIFEST" 2>&1 | tee -a raw/result.txt; }
vm "loaded"; r "after load"
for step in "A coding" "B careful" "C patient" "D precise"; do
  set -- $step
  "$PY" -I probe.py "read-$1" "$2" $URL raw/serve.log 2>&1 | tee -a raw/result.txt
  r "after read $1"; vm "after read $1"
done
LMK_HOME=$HOME_T "$PY" -P -m lmk status > raw/status.txt 2>&1
