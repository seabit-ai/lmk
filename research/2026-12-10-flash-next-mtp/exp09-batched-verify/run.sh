#!/bin/bash
# exp09: exp07's arm `on` three times, with the per-row products off for projections, for the MoE, and for both. The resident lmk is stopped for the run and started again at the end.
# usage: run.sh <folder with the split draft from exp01>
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
T=$(mktemp -d ~/.cache/lmk-fmt-exp09-XXXX); PID=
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
  FMT_PATCH=$4 FMT_DRAFT=$3 FMT_TIMING=$R/timing-$1.jsonl LMK_HOME=$H "$PY" -P "$X/serve_batched.py" > "$R/serve-$1.log" 2>&1 & PID=$!
  until curl -s -m 2 $URL/lmk/v1/status >/dev/null; do sleep 2; kill -0 $PID 2>/dev/null || { say "$1: server ended: $(grep -h ERROR "$R/serve-$1.log" | tail -1 | cut -c1-400)"; PID=; return 1; }; done
  local ID; ID=$(curl -s $URL/v1/models | "$PY" -I -c 'import json,sys; print(json.load(sys.stdin)["data"][0]["id"])')
  say "$1 up · $(LMK_HOME=$H "$PY" -P -m lmk status 2>&1 | grep -E 'settings|memory' | tr -s ' ' | tr '\n' '|' | cut -c1-420)"
  curl -s $URL/v1/chat/completions -H 'Content-Type: application/json' -d "{\"model\": \"$ID\", \"temperature\": 0, \"max_tokens\": 300, \"messages\": [{\"role\": \"user\", \"content\": \"Explain in a short paragraph how a hash map handles collisions.\"}]}" > /dev/null; touch "$R/timing-$1.jsonl.go"; say "$1 warm-up done"
  curl -s $URL/v1/chat/completions -H 'Content-Type: application/json' -d "{\"model\": \"$ID\", \"temperature\": 0, \"max_tokens\": 400, \"messages\": [{\"role\": \"user\", \"content\": \"Write a Python function that parses an ISO 8601 date string without using datetime, with tests.\"}]}" | "$PY" -I -c 'import json,sys; d=json.load(sys.stdin); print("usage", d.get("usage"))' | sed "s/^/$1 /" | tee -a "$R/run.log"
  curl -s $URL/lmk/v1/status | "$PY" -I -c 'import json,sys; d=json.load(sys.stdin).get("draft") or {}; print("draft accepted", d.get("accepted"), "of", d.get("drafted"))' | sed "s/^/$1 /" | tee -a "$R/run.log"
  curl -s $URL/lmk/v1/status | "$PY" -I -c 'import json,sys; m=json.load(sys.stdin)["memory"]; print("lmk holds", m["lmk_gpu_bytes"], "peak", m["lmk_gpu_peak_in_use_bytes"])' | tee -a "$R/run.log"
  kill $PID; wait $PID 2>/dev/null; PID=; sleep 3; tail -1 "$R/timing-$1.jsonl" | tee -a "$R/run.log"; rm -f "$R/timing-$1.jsonl.go"
}
D="  speculative_decoding: true\n  draft_weights: $DRAFT\n"
arm proj "$D" 1 proj
arm moe "$D" 1 moe
arm both "$D" 1 both
