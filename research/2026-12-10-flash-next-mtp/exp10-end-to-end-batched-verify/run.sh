#!/bin/bash
# exp10: end to end, one session: no draft; the draft as exp02; the draft with the per-row projections off (exp09 `proj`). The resident lmk is stopped for the run and started again at the end.
# usage: run.sh <folder for the split draft, outside the repo>
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$(cd "$X/../../.." && pwd); cd "$L" || exit 1; mkdir -p "$X/raw"
DRAFT=$1; R=$X/raw
PY=$L/.venv/bin/python; export PYTHONPATH=$L/.engine/mlx-engine:$L; URL=http://127.0.0.1:1236; LMK=~/.local/bin/lmk
MODEL=$(ls -d ~/.cache/huggingface/hub/models--Jundot--Qwen3.8-Flash-Next-oQ4e-mtp/snapshots/*/ | tail -1); MODEL=${MODEL%/}
say() { echo "$(date +%T) $*" | tee -a "$R/run.log"; }
echo "lmk $(git rev-parse --short HEAD) engine $(git -C .engine/mlx-engine rev-parse --short HEAD) model $(basename "$MODEL") $(date)" | tee "$R/run.log"
STATUS=$($LMK status 2>&1); WAS_UP=0
if echo "$STATUS" | grep -q "lmk is up"; then
  echo "$STATUS" | grep -q "answering 0 of" && echo "$STATUS" | grep -q "waiting 0 of" || { say "resident lmk is busy; not starting"; exit 1; }
  WAS_UP=1
else
  say "resident lmk is not running (it is left as it is at the end)"   # the first try of this script said "busy" here: wrong, nothing ran
fi
T=$(mktemp -d ~/.cache/lmk-fmt-exp10-XXXX); PID=
finish() { [ -n "$PID" ] && kill $PID 2>/dev/null && wait $PID 2>/dev/null; rm -rf "$T"; [ $WAS_UP = 1 ] && $LMK up > "$R/resident-up.txt" 2>&1
           sed -i '' "s#$HOME#\$HOME#g" "$R"/*.txt "$R"/*.log "$R"/*.jsonl 2>/dev/null; say "done"; }
trap finish EXIT
[ $WAS_UP = 1 ] && { $LMK down > "$R/resident-down.txt" 2>&1; say "resident down exit $?"; }

if [ ! -f "$DRAFT/model.safetensors" ]; then
  s=$(date +%s)
  "$PY" -I -c "
import sys
from mlx_vlm.speculative.drafters.qwen4_exp_mtp.split import split_qwen4_exp_mtp
split_qwen4_exp_mtp(sys.argv[1], sys.argv[2])" "$MODEL" "$DRAFT" > "$R/split.log" 2>&1
  say "split exit $? in $(( $(date +%s) - s )) s · $(du -sh "$DRAFT" | cut -f1) · $(ls "$DRAFT" | tr '\n' ' ')"
fi
cp "$DRAFT/config.json" "$R/draft-config.json" 2>/dev/null

arm() {  # name, extra lines under model:
  local H=$T/home-$1; mkdir -p "$H/cache" "$H/logs"
  printf 'model:\n  path: %s\n  ngram_table: ssd\n  reasoning_effort: low\n%b\nlisten: {port: 1236}\ncache: {dir: "%s/cache", max_size: 20G}\n' "$MODEL" "$2" "$H" > "$H/config.yaml"
  FMT_DRAFT=$3 FMT_PATCH=$4 LMK_HOME=$H "$PY" -P "$X/serve_e2e.py" > "$R/serve-$1.log" 2>&1 & PID=$!
  until curl -s -m 2 $URL/lmk/v1/status >/dev/null; do sleep 2; kill -0 $PID 2>/dev/null || { say "$1: server ended: $(grep -h ERROR "$R/serve-$1.log" | tail -1 | cut -c1-400)"; PID=; return 1; }; done
  local ID; ID=$(curl -s $URL/v1/models | "$PY" -I -c 'import json,sys; print(json.load(sys.stdin)["data"][0]["id"])')
  say "$1 up · $(LMK_HOME=$H "$PY" -P -m lmk status 2>&1 | grep -E 'settings|memory' | tr -s ' ' | tr '\n' '|' | cut -c1-420)"
  LMK_HOME=$H "$PY" -P -m lmk bench --url $URL > "$R/bench-$1.txt" 2>&1; say "$1 bench exit $?"
  grep -E "answer  |prefill  |decode" "$R/bench-$1.txt" | cut -c1-140 | tee -a "$R/run.log"
  "$PY" -I "$X/../exp01-own-mtp-head-on-flash-next/probe.py" $URL "$ID" "$R/probe-$1.jsonl" 2>&1 | sed "s/^/$1 /" | tee -a "$R/run.log"
  local a b; a=$(curl -s $URL/lmk/v1/status | "$PY" -I -c 'import json,sys; d=json.load(sys.stdin).get("draft") or {}; print(d.get("accepted",0), d.get("drafted",0))')
  say "$1 tasks: $("$PY" -I research/2026-12-07-qwen4-spike/exp12-listing-gate/tasks.py $URL "$ID" 3 "$R/tasks-$1" 2>"$R/tasks-$1.err")"
  b=$(curl -s $URL/lmk/v1/status | "$PY" -I -c 'import json,sys; d=json.load(sys.stdin).get("draft") or {}; print(d.get("accepted",0), d.get("drafted",0))')
  say "$1 tasks draft accepted/drafted before: $a · after: $b"
  curl -s $URL/lmk/v1/status | "$PY" -I -c 'import json,sys; m=json.load(sys.stdin)["memory"]; print("lmk holds", m["lmk_gpu_bytes"], "peak", m["lmk_gpu_peak_in_use_bytes"])' | tee -a "$R/run.log"
  kill $PID; wait $PID 2>/dev/null; PID=; sleep 3
}
D="  speculative_decoding: true\n  draft_weights: $DRAFT\n"
arm off "" 0 none
arm on "$D" 1 none
arm onproj "$D" 1 proj
