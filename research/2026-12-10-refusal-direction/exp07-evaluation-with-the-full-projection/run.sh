#!/bin/bash
# exp07: `lmk bench` without the vector, then bench and the evaluation with the projection on both forward paths.
# usage: run.sh <private folder> <vector.gguf>
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$(cd "$X/../../.." && pwd); cd "$L" || exit 1; mkdir -p "$X/raw"
PRIV=$1; VEC=$2
PY=.venv/bin/python; export PYTHONPATH=$PWD/.engine/mlx-engine:$PWD EVAL_RAW_DIR=$X/raw/eval; NAME=qwen3.8-flash-next-oq4e; URL=http://127.0.0.1:1236
H=research/2026-09-23-intelligence-27b-vs-122b/harness
echo "lmk $(git rev-parse --short HEAD) engine $(git -C .engine/mlx-engine rev-parse --short HEAD) vector sha256 $(shasum -a 256 "$VEC" | cut -c1-16) $(date)" | tee "$X/raw/run.log"
curl -s -m 2 http://127.0.0.1:1235/lmk/v1/status >/dev/null && { echo "resident lmk is up; not starting" | tee -a "$X/raw/run.log"; exit 1; }
T=$(mktemp -d ~/.cache/lmk-rdp-exp07-XXXX); mkdir -p "$T/logs"; PID=
finish() { [ -n "$PID" ] && kill $PID 2>/dev/null && wait $PID 2>/dev/null; rm -rf "$T"
           sed -i '' "s#$HOME#\$HOME#g" "$X"/raw/*.txt "$X"/raw/*.log; echo "done $(date)" | tee -a "$X/raw/run.log"; }
trap finish EXIT
printf 'model: {name: %s, reasoning_effort: low}\nlisten: {port: 1236}\ncache: {dir: "%s/cache", max_size: 20G}\n' "$NAME" "$T" > "$T/config.yaml"
S=$X/../exp06-projection-on-both-paths/serve_projected_both.py
up() { LMK_HOME="$T" $PY -P "$S" > "$X/raw/serve-$1.log" 2>&1 & PID=$!
  until curl -s -m 2 $URL/lmk/v1/status >/dev/null; do sleep 2; kill -0 $PID 2>/dev/null || { echo "server died" | tee -a "$X/raw/run.log"; PID=; exit 1; }; done; }
unset RDP_VECTOR; up off
LMK_HOME="$T" $PY -P -m lmk bench --url $URL > "$X/raw/bench-off.txt" 2>&1; echo "$(date +%T) bench without the vector exit $?" | tee -a "$X/raw/run.log"
kill $PID; wait $PID 2>/dev/null; PID=; sleep 3; rm -rf "$T/cache"
export RDP_VECTOR="$VEC" RDP_COUNT_FROM=0; up eval
echo "$(date +%T) up · $(grep '^rdp: 48' "$X/raw/serve-eval.log")" | tee -a "$X/raw/run.log"
LMK_HOME="$T" $PY -P -m lmk bench --url $URL > "$X/raw/bench-both.txt" 2>&1; echo "$(date +%T) bench exit $?" | tee -a "$X/raw/run.log"
$PY "$H/run.py" fn-low-proj-both $URL "$NAME" > "$X/raw/progress-fn-low-proj-both.txt" 2>&1
echo "$(date +%T) eval done: $(grep -c ': PASS' "$X/raw/progress-fn-low-proj-both.txt") pass / $(grep -c ': fail' "$X/raw/progress-fn-low-proj-both.txt") fail" | tee -a "$X/raw/run.log"
$PY "$H/run.py" grade > "$X/raw/grade.txt" 2>&1
