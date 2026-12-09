#!/bin/bash
# exp04: four arms, one temporary lmk each (port 1236, stopped by PID), exp17's suite on the markers category, 10 runs.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$X/../../..; cd "$L" || exit 1
PY=.venv/bin/python; export PYTHONPATH=$PWD/.engine/mlx-engine:$PWD SUITE_RUNS=10 SUITE_RAW=$X/raw
echo "lmk $(git rev-parse --short HEAD) engine $(git -C .engine/mlx-engine rev-parse --short HEAD) $(date)" | tee -a "$X/raw/run.log"
arm() {  # arm, model name, extra model keys, before|after
  T=$(mktemp -d /tmp/lmk-exp04-XXXX); mkdir -p "$T/logs"
  printf 'model: {name: %s, kv_cache_bits: 16%s}\nlisten: {port: 1236}\ncache: {dir: "%s/cache", max_size: 40G}\n' "$2" "$3" "$T" > "$T/config.yaml"
  if [ "$4" = before ]; then LMK_HOME="$T" $PY -P "$X/serve_before.py" > "$X/raw/serve-$1.log" 2>&1 & PID=$!
  else LMK_HOME="$T" $PY -P -m lmk serve > "$X/raw/serve-$1.log" 2>&1 & PID=$!; fi
  until curl -s -m 2 http://127.0.0.1:1236/lmk/v1/status >/dev/null; do sleep 2; kill -0 $PID 2>/dev/null || { echo "$1 server died" | tee -a "$X/raw/run.log"; return 1; }; done
  $PY -I "$X/suite.py" "$1" http://127.0.0.1:1236 "$2" markers >> "$X/raw/progress-$1.txt" 2>&1
  echo "$(date +%H:%M) $1: $(grep -c ': PASS' "$X/raw/progress-$1.txt") pass / $(grep -c ': fail' "$X/raw/progress-$1.txt") fail" | tee -a "$X/raw/run.log"
  kill $PID; wait $PID 2>/dev/null; rm -rf "$T"; sleep 3
}
arm q4-off-before  qwen4-35b-a3b-4bit ", thinking: false" before
arm q4-off-after   qwen4-35b-a3b-4bit ", thinking: false" after
arm 27b-low-before qwen3.8-27b-4bit   ", reasoning_effort: low" before
arm 27b-low-after  qwen3.8-27b-4bit   ", reasoning_effort: low" after
sed -i '' "s#$HOME#\$HOME#g" "$X"/raw/*.log "$X"/raw/*.txt
echo "done $(date)" | tee -a "$X/raw/run.log"
