#!/bin/bash
# exp17: one temporary lmk per arm (port 1236, stopped by PID), then suite.py. Finished items are skipped on a rerun.
# usage: run.sh [arm ...]   arms: q4-off q4-low q4-high 27b-low (default: q4-off 27b-low)
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$X/../../..; cd "$L" || exit 1
PY=.venv/bin/python; export PYTHONPATH=$PWD/.engine/mlx-engine:$PWD
echo "lmk $(git rev-parse --short HEAD) engine $(git -C .engine/mlx-engine rev-parse --short HEAD) $(date)" | tee -a "$X/run.log"
arm() {  # arm, model name, extra model keys
  T=$(mktemp -d /tmp/lmk-exp17-XXXX); mkdir -p "$T/logs"
  printf 'model: {name: %s, kv_cache_bits: 16%s}\nlisten: {port: 1236}\ncache: {dir: "%s/cache", max_size: 40G}\n' "$2" "$3" "$T" > "$T/config.yaml"
  LMK_HOME="$T" $PY -P -m lmk serve > "$X/serve-$1.log" 2>&1 & PID=$!
  until curl -s -m 2 http://127.0.0.1:1236/lmk/v1/status >/dev/null; do sleep 2; kill -0 $PID 2>/dev/null || { echo "$1 server died" | tee -a "$X/run.log"; return 1; }; done
  echo "$(date +%H:%M) $1 up" | tee -a "$X/run.log"
  $PY -I "$X/suite.py" "$1" http://127.0.0.1:1236 "$2" >> "$X/progress-$1.txt" 2>&1
  echo "$(date +%H:%M) $1 done: $(grep -c ': PASS' "$X/progress-$1.txt") pass / $(grep -c ': fail' "$X/progress-$1.txt") fail" | tee -a "$X/run.log"
  kill $PID; wait $PID 2>/dev/null; rm -rf "$T"; sleep 3
}
for a in ${@:-q4-off 27b-low}; do
  case $a in
    q4-low)  arm q4-low  qwen4-35b-a3b-4bit ", reasoning_effort: low" ;;
    q4-off)  arm q4-off  qwen4-35b-a3b-4bit ", thinking: false" ;;
    q4-high) arm q4-high qwen4-35b-a3b-4bit "" ;;
    27b-low) arm 27b-low qwen3.8-27b-4bit   ", reasoning_effort: low" ;;
    *) echo "unknown arm $a" ;;
  esac
done
$PY -I "$X/suite.py" grade > "$X/grade.txt" 2>&1
sed -i '' "s#$HOME#\$HOME#g" "$X"/*.log "$X"/*.txt
echo "done $(date)" | tee -a "$X/run.log"
