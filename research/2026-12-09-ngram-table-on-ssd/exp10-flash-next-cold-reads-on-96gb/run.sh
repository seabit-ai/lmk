#!/bin/bash
# exp10: one temporary lmk on port 1236, Flash-Next oQ4e, table on SSD, five reads in a row (see README).
# The resident lmk is stopped for the run and started again.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$(cd "$X/../../.." && pwd); cd "$L" || exit 1; mkdir -p "$X/raw"; R=$X/raw
export PYTHONPATH=$L/.engine/mlx-engine:$L; PY=$L/.venv/bin/python; LMK=~/.local/bin/lmk; URL=http://127.0.0.1:1236
MANIFEST=~/.lmk/model-view/ngram-table.json
say() { echo "$(date +%T) $*" | tee -a "$R/run.log"; }
echo "lmk $(git rev-parse --short HEAD) engine $(git -C .engine/mlx-engine rev-parse --short HEAD) $(date)" | tee -a "$R/run.log"
STATUS=$($LMK status 2>&1); WAS_UP=0
if echo "$STATUS" | grep -q "lmk is up"; then
  echo "$STATUS" | grep -q "answering 0 of" && echo "$STATUS" | grep -q "waiting 0 of" || { say "resident lmk is busy; not starting"; exit 1; }
  WAS_UP=1
fi
T=$(mktemp -d ~/.cache/lmk-ngt-exp10-XXXX); PID=
finish() { [ -n "$PID" ] && kill $PID 2>/dev/null && wait $PID 2>/dev/null; rm -rf "$T"; [ $WAS_UP = 1 ] && $LMK up > "$R/resident-up.txt" 2>&1
           sed -i '' "s#$HOME#\$HOME#g" "$R"/*; say "done"; }
trap finish EXIT
[ $WAS_UP = 1 ] && { $LMK down > "$R/resident-down.txt" 2>&1; say "resident down exit $?"; }
r() { "$PY" -I "$X/residency.py" "$1" "$MANIFEST" 2>&1 | tee -a "$R/result.txt"; }
p() { "$PY" -P "$X/probe.py" "$1" "$2" "$1-$RANDOM$RANDOM" $URL "$R/serve.log" 2>&1 | tee -a "$R/result.txt"; r "after $1"; }

r "before the server starts"
mkdir -p "$T/cache" "$T/logs"
printf 'model:\n  name: qwen3.8-flash-next-oq4e\n  ngram_table: ssd\n  reasoning_effort: low\nlisten: {port: 1236}\ncache: {dir: "%s/cache", max_size: 20G}\nlog: {dir: "%s/logs"}\n' "$T" "$T" > "$T/config.yaml"
LMK_HOME=$T "$PY" -P -m lmk serve > "$R/serve.log" 2>&1 & PID=$!
until curl -s -m 2 $URL/v1/models | grep -q '"id"'; do sleep 2; kill -0 $PID 2>/dev/null || { say "server ended"; PID=; exit 1; }; done
curl -s $URL/v1/chat/completions -H 'Content-Type: application/json' -d '{"model": "qwen3.8-flash-next-oq4e", "max_tokens": 1, "messages": [{"role": "user", "content": "hi"}]}' > /dev/null
say "up and warmed with one short request (pid $PID)"
r "after load"
p A dataclasses.py
p B dataclasses.py
p C bench
p D pathlib.py
p E dataclasses.py
