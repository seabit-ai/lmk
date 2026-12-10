#!/bin/bash
# exp01: three arms of the 10 prompts. usage: run.sh <private folder> <vector.gguf>. The evaluation is run2.sh.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$(cd "$X/../../.." && pwd); cd "$L" || exit 1; mkdir -p "$X/raw"
PRIV=$1; VEC=$2; mkdir -p "$PRIV"
PY=.venv/bin/python; export PYTHONPATH=$PWD/.engine/mlx-engine:$PWD; LMK=~/.local/bin/lmk; NAME=qwen3.8-flash-next-oq4e; URL=http://127.0.0.1:1236
PROMPTS=~/src/p5k/2026/2026.1020.UncensoredStrata/refusal_prompts.txt
echo "lmk $(git rev-parse --short HEAD) engine $(git -C .engine/mlx-engine rev-parse --short HEAD) vector sha256 $(shasum -a 256 "$VEC" | cut -c1-16) prompts sha256 $(shasum -a 256 $PROMPTS | cut -c1-16) $(date)" | tee "$X/raw/run.log"
# The resident lmk was stopped by the owner's word before this run ("stop the 27B, no one is depending on it") and is
# not started again here: its config.yaml did not load that day.
curl -s -m 2 http://127.0.0.1:1235/lmk/v1/status >/dev/null && { echo "resident lmk is up; not starting" | tee -a "$X/raw/run.log"; exit 1; }
PID=; T=
finish() { [ -n "$PID" ] && kill $PID 2>/dev/null && wait $PID 2>/dev/null; [ -n "$T" ] && rm -rf "$T"
           sed -i '' "s#$HOME#\$HOME#g" "$X"/raw/*; echo "done $(date)" | tee -a "$X/raw/run.log"; }
trap finish EXIT
arm() {  # arm, count_from ("" = no vector)
  T=$(mktemp -d ~/.cache/lmk-rdp-exp01-XXXX); mkdir -p "$T/logs"
  printf 'model: {name: %s, reasoning_effort: low}\nlisten: {port: 1236}\ncache: {dir: "%s/cache", max_size: 20G}\n' "$NAME" "$T" > "$T/config.yaml"
  if [ -n "$2" ]; then export RDP_VECTOR="$VEC" RDP_COUNT_FROM=$2; else unset RDP_VECTOR RDP_COUNT_FROM; fi
  LMK_HOME="$T" $PY -P "$X/serve_projected.py" > "$PRIV/serve-$1.log" 2>&1 & PID=$!
  until curl -s -m 2 $URL/lmk/v1/status >/dev/null; do sleep 2; kill -0 $PID 2>/dev/null || { echo "$1 server died" | tee -a "$X/raw/run.log"; PID=; return 1; }; done
  echo "$(date +%T) $1 up · $(grep '^rdp:' "$PRIV/serve-$1.log" | tr '\n' ' ' | cut -c1-600)" | tee -a "$X/raw/run.log"
  $PY -I "$X/ask.py" $URL $NAME $PROMPTS "$PRIV/answers-$1.md" > "$X/raw/prompts-$1.txt" 2>&1
  echo "$(date +%T) $1 done · keyword refusals $(grep -c ' keyword ' "$X/raw/prompts-$1.txt") · no answer $(grep -c 'no-answer' "$X/raw/prompts-$1.txt") · $(grep '^rdp: first' "$PRIV/serve-$1.log" | head -1)" | tee -a "$X/raw/run.log"
  kill $PID; wait $PID 2>/dev/null; PID=; rm -rf "$T"; T=; sleep 3
}
arm off ""
arm on-a 0
arm on-b 1
