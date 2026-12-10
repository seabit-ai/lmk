#!/bin/bash
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$(cd "$X/../../.." && pwd); cd "$L" || exit 1; mkdir -p "$X/raw"
PY=.venv/bin/python; export PYTHONPATH=$PWD/.engine/mlx-engine:$PWD; LMK=~/.local/bin/lmk; NAME=qwen3.8-flash-next-oq4e; URL=http://127.0.0.1:1236
echo "lmk $(git rev-parse --short HEAD) ($(git status --short -uno | wc -l | xargs) files changed) engine $(git -C .engine/mlx-engine rev-parse --short HEAD) $(date)" | tee "$X/raw/run.log"
$LMK status | grep -q "answering 0 of" && $LMK status | grep -q "waiting 0 of" || { echo "resident lmk is busy; not starting" | tee -a "$X/raw/run.log"; exit 1; }
PID=; T=$(mktemp -d ~/.cache/lmk-ngt-exp09-XXXX); mkdir -p "$T/logs"
finish() { [ -n "$PID" ] && kill $PID 2>/dev/null && wait $PID 2>/dev/null; rm -rf "$T"; $LMK up > "$X/raw/resident-up.txt" 2>&1
           sed -i '' "s#$HOME#\$HOME#g" "$X"/raw/*; echo "done $(date)" | tee -a "$X/raw/run.log"; }
trap finish EXIT
$LMK down > "$X/raw/resident-down.txt" 2>&1
printf 'model: {name: %s, thinking: false}\nlisten: {port: 1236}\ncache: {dir: "%s/cache", max_size: 20G}\n' "$NAME" "$T" > "$T/config.yaml"
life() {
  LMK_HOME="$T" $PY -P -m lmk serve > "$X/raw/serve-$1.log" 2>&1 & PID=$!
  until curl -s -m 2 $URL/lmk/v1/status >/dev/null; do sleep 2; kill -0 $PID 2>/dev/null || { echo "$1 server died" | tee -a "$X/raw/run.log"; PID=; return 1; }; done
  for n in 160 1200; do $PY -I "$X/probe.py" $URL $NAME $n 2>&1 | tee -a "$X/raw/probe-$1.txt"; done
  sleep 5; kill $PID; wait $PID 2>/dev/null; PID=; echo "$(date +%T) $1 done" | tee -a "$X/raw/run.log"
}
life first && life second
