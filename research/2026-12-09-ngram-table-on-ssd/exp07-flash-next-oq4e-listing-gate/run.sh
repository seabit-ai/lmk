#!/bin/bash
# exp07: the listing gate for Flash-Next oQ4e with its n-gram table on SSD. The resident lmk is stopped for
# the run and started again at the end.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$(cd "$X/../../.." && pwd); cd "$X" || exit 1; mkdir -p raw
ENGINE=$L/.engine/mlx-engine; PY="$L/.venv/bin/python"; URL=http://127.0.0.1:1299; LMK=~/.local/bin/lmk
export PYTHONPATH="$ENGINE:$L"
MODEL=$(ls -d ~/.cache/huggingface/hub/models--Jundot--Qwen3.8-Flash-Next-oQ4e-mtp/snapshots/*/ | tail -1); MODEL=${MODEL%/}
echo "lmk $(git -C "$L" rev-parse --short HEAD) engine $(git -C "$ENGINE" rev-parse --short HEAD) model $(basename "$MODEL") $(date)" | tee raw/run.log
$LMK status | grep -q "answering 0 of" && $LMK status | grep -q "waiting 0 of" || { echo "resident lmk is busy; not starting" | tee -a raw/run.log; exit 1; }
WORK=$(mktemp -d ~/.cache/lmk-ngt-exp07-XXXX); PID=
finish() { [ -n "$PID" ] && kill $PID 2>/dev/null && wait $PID 2>/dev/null; rm -rf "$WORK"; $LMK up > raw/resident-up.txt 2>&1
           sed -i '' -e "s#$HOME#\$HOME#g" raw/*; echo "done $(date +%T)" | tee -a raw/run.log; }
trap finish EXIT
$LMK down > raw/resident-down.txt 2>&1; echo "resident down exit $?" | tee -a raw/run.log

itest() { # name, thinking, test file
  ( cd "$L" && LMK_ITEST=1 LMK_ITEST_MODEL="$MODEL" LMK_ITEST_NGRAM_TABLE=ssd LMK_ITEST_THINKING=$2 \
      "$PY" -m pytest -q -s "tests/$3" -m itest ) > "raw/itest-$1.txt" 2>&1
  echo "itest $1: exit $? · $(tail -1 "raw/itest-$1.txt") · $(date +%T)" | tee -a raw/run.log; }
itest chat-thinking-off off test_itest_chat.py
itest persist off test_itest_persist.py
itest chat-thinking-on on test_itest_chat.py

tasks() { # name, extra config lines under model:
  local H=$WORK/home-$1; mkdir -p "$H/cache" "$H/logs"
  { echo "model:"; echo "  path: $MODEL"; printf '%b' "$2"
    printf 'listen:\n  host: 127.0.0.1\n  port: 1299\ncache:\n  dir: %s/cache\n  max_size: 20G\n' "$H"; } > "$H/config.yaml"
  LMK_HOME=$H "$PY" -P -m lmk serve > "raw/serve-$1.log" 2>&1 &
  PID=$!
  for i in $(seq 1 600); do curl -sf $URL/v1/models >/dev/null 2>&1 && break; kill -0 $PID 2>/dev/null || break; sleep 2; done
  curl -sf $URL/v1/models >/dev/null || { echo "$1: did not come up" | tee -a raw/run.log; tail -5 "raw/serve-$1.log" | cut -c1-600 | tee -a raw/run.log; PID=; return; }
  local ID; ID=$(curl -s $URL/v1/models | "$PY" -I -c 'import json,sys; print(json.load(sys.stdin)["data"][0]["id"])')
  echo "tasks $1: $("$PY" -I "$L/research/2026-12-07-qwen4-spike/exp12-listing-gate/tasks.py" $URL "$ID" 5 "raw/tasks-$1" 2>"raw/tasks-$1.err") · $(date +%T)" | tee -a raw/run.log
  LMK_HOME=$H "$PY" -P -m lmk status > "raw/status-$1.txt" 2>&1
  kill $PID; wait $PID 2>/dev/null; PID=
}
tasks thinking-xhigh ""
tasks thinking-low "  reasoning_effort: low\n"
