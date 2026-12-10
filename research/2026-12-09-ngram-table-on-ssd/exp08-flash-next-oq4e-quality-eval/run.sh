#!/bin/bash
# exp08: the 2026-09-23 evaluation on Flash-Next oQ4e served by name, thinking off then low. One temporary lmk
# per arm (port 1236), stopped by PID. The resident lmk is stopped for the run and started again at the end.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$(cd "$X/../../.." && pwd); cd "$L" || exit 1; mkdir -p "$X/raw"
PY=.venv/bin/python; export PYTHONPATH=$PWD/.engine/mlx-engine:$PWD EVAL_RAW_DIR=$X/raw; LMK=~/.local/bin/lmk
H=research/2026-09-23-intelligence-27b-vs-122b/harness; NAME=qwen3.8-flash-next-oq4e
echo "lmk $(git rev-parse --short HEAD) ($(git status --short -uno | wc -l | xargs) files changed) engine $(git -C .engine/mlx-engine rev-parse --short HEAD) $(date)" | tee "$X/run.log"
$LMK status | grep -q "answering 0 of" && $LMK status | grep -q "waiting 0 of" || { echo "resident lmk is busy; not starting" | tee -a "$X/run.log"; exit 1; }
PID=; T=
finish() { [ -n "$PID" ] && kill $PID 2>/dev/null && wait $PID 2>/dev/null; [ -n "$T" ] && rm -rf "$T"; $LMK up > "$X/resident-up.txt" 2>&1
           sed -i '' "s#$HOME#\$HOME#g" "$X"/*.log "$X"/*.txt; echo "done $(date)" | tee -a "$X/run.log"; }
trap finish EXIT
$LMK down > "$X/resident-down.txt" 2>&1
arm() {  # arm, extra model keys, bench?
  T=$(mktemp -d ~/.cache/lmk-ngt-exp08-XXXX); mkdir -p "$T/logs"
  printf 'model: {name: %s%s}\nlisten: {port: 1236}\ncache: {dir: "%s/cache", max_size: 20G}\n' "$NAME" "$2" "$T" > "$T/config.yaml"
  LMK_HOME="$T" $PY -P -m lmk serve > "$X/serve-$1.log" 2>&1 & PID=$!
  until curl -s -m 2 http://127.0.0.1:1236/lmk/v1/status >/dev/null; do sleep 2; kill -0 $PID 2>/dev/null || { echo "$1 server died" | tee -a "$X/run.log"; PID=; return 1; }; done
  echo "$(date +%H:%M) $1 up" | tee -a "$X/run.log"
  LMK_HOME="$T" $PY -P -m lmk status > "$X/status-$1.txt" 2>&1
  [ "$3" = bench ] && { LMK_HOME="$T" $PY -P -m lmk bench --url http://127.0.0.1:1236 > "$X/bench-$1.txt" 2>&1; echo "$(date +%H:%M) bench exit $?" | tee -a "$X/run.log"; }
  $PY "$H/run.py" "$1" http://127.0.0.1:1236 "$NAME" > "$X/progress-$1.txt" 2>&1
  echo "ARM DONE" >> "$X/progress-$1.txt"
  echo "$(date +%H:%M) $1 done: $(grep -c ': PASS' "$X/progress-$1.txt") pass / $(grep -c ': fail' "$X/progress-$1.txt") fail" | tee -a "$X/run.log"
  kill $PID; wait $PID 2>/dev/null; PID=; rm -rf "$T"; T=; sleep 3
}
arm fn-off ", thinking: false" bench
arm fn-low ", reasoning_effort: low" nobench
$PY "$H/run.py" grade > "$X/grade.txt" 2>&1
