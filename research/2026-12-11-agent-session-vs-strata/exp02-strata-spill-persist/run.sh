#!/bin/bash
# exp02: exp01's strata arm again, with --conversation-spill-persist added to the engine arguments. tasks.py and
# session.py are exp01's. After each stop the spill folder is listed.
# Each arm: start the server, one warm-up request, tasks.py (3 agent tasks x 5 rounds), session.py phase a (steps 0-8),
# restart the server, session.py phase b (steps 9-10), stop. The resident lmk is stopped for the run and started again.
set -u
X=$(cd "$(dirname "$0")" && pwd); E=$X/../exp01-three-arms; L=$(cd "$X/../../.." && pwd); cd "$L" || exit 1; mkdir -p "$X/raw"; R=$X/raw
export PYTHONPATH=$L/.engine/mlx-engine:$L; PY=$L/.venv/bin/python; LMK=~/.local/bin/lmk; COMMIT=$(git rev-parse --short main)
SPY=~/src/Strata/terminal/.venv/bin/python; SSERVER=~/src/Strata/terminal/serve/server.py; SCONF=~/src/Strata/engine/strata-iq3_s.json
ARMS=strata; SPILL=~/src/Strata-data/conversation-spill
say() { echo "$(date +%T) $*" | tee -a "$R/run.log"; }
echo "lmk $(git rev-parse --short HEAD) session files from $COMMIT strata $(git -C ~/src/Strata rev-parse --short HEAD) $(date)" | tee -a "$R/run.log"
STATUS=$($LMK status 2>&1); WAS_UP=0
if echo "$STATUS" | grep -q "lmk is up"; then
  echo "$STATUS" | grep -q "answering 0 of" && echo "$STATUS" | grep -q "waiting 0 of" || { say "resident lmk is busy; not starting"; exit 1; }
  WAS_UP=1
fi
T=$(mktemp -d ~/.cache/lmk-asv-exp01-XXXX); PID=
finish() { [ -n "$PID" ] && kill $PID 2>/dev/null && wait $PID 2>/dev/null; rm -rf "$T"; [ $WAS_UP = 1 ] && $LMK up > "$R/resident-up.txt" 2>&1
           sed -i '' "s#$HOME#\$HOME#g" "$R"/*.txt "$R"/*.log "$R"/*.jsonl 2>/dev/null; say "done"; }
trap finish EXIT
[ $WAS_UP = 1 ] && { $LMK down > "$R/resident-down.txt" 2>&1; say "resident down exit $?"; }

start() {  # arm -> sets PID, URL, ID; returns 1 if the server ended
  local s=$(date +%s)
  case $1 in
    strata) URL=http://127.0.0.1:8080/v1
            "$SPY" -c 'import json,sys; c=json.load(open(sys.argv[1])); c["reasoning_effort"]="low"; c["args"].append("--conversation-spill-persist"); json.dump(c,open(sys.argv[2],"w"),indent=1)' "$SCONF" "$T/strata.json"
            (cd ~/src/Strata/terminal && exec "$SPY" "$SSERVER" --engine strata --config "$T/strata.json" --port 8080) >> "$R/serve-$1.log" 2>&1 & PID=$! ;;
    lmk-*)  URL=http://127.0.0.1:1236/v1; local H=$T/home-$1; mkdir -p "$H/cache" "$H/logs"
            if [ $1 = lmk-fn ]; then M='  name: qwen3.8-flash-next-oq4e\n  ngram_table: ssd\n  reasoning_effort: low\n'
            else M='  name: qwen3.8-27b-4bit\n  reasoning_effort: low\n  speculative_decoding: true\n'; fi
            printf "model:\n${M}listen: {port: 1236}\ncache: {dir: \"%s/cache\", max_size: 60G}\nlog: {dir: \"%s/logs\"}\n" "$H" "$H" > "$H/config.yaml"
            LMK_HOME=$H "$PY" -P -m lmk serve >> "$R/serve-$1.log" 2>&1 & PID=$! ;;
  esac
  until curl -s -m 2 "$URL/models" | grep -q '"id"'; do sleep 2; kill -0 $PID 2>/dev/null || { say "$1: server ended"; PID=; return 1; }; done
  ID=$(curl -s "$URL/models" | "$PY" -I -c 'import json,sys; print(json.load(sys.stdin)["data"][0]["id"])')
  curl -s "$URL/chat/completions" -H 'Content-Type: application/json' -d "{\"model\": \"$ID\", \"max_tokens\": 1, \"messages\": [{\"role\": \"user\", \"content\": \"hi\"}]}" > /dev/null
  say "$1 up in $(( $(date +%s) - s )) s (model id $ID, pid $PID)"
}
spill_lines() { grep -a "conversation cache" ~/src/Strata/engine/strata-iq3_s.log | tail -2 >> "$R/engine-spill-lines.txt"; }
stop() { kill $PID; wait $PID 2>/dev/null; PID=; sleep 5; say "spill folder: $(find "$SPILL" -type f | wc -l | xargs) files, $(du -sh "$SPILL" | cut -f1)"; }

for A in $ARMS; do
  start $A || continue; spill_lines
  say "$A tasks: $("$PY" -I "$E/tasks.py" "${URL%/v1}" "$ID" 5 "$R/tasks-$A" 2>"$R/tasks-$A.err")"
  "$PY" -I "$E/session.py" "$URL" "$ID" $A a "$T/state-$A.json" "$R/session.jsonl" $COMMIT >> "$R/run.log" 2>>"$R/session-$A.err"
  say "$A phase a exit $?"
  stop; say "$A stopped; restarting"
  start $A || continue; spill_lines
  "$PY" -I "$E/session.py" "$URL" "$ID" $A b "$T/state-$A.json" "$R/session.jsonl" $COMMIT >> "$R/run.log" 2>>"$R/session-$A.err"
  say "$A phase b exit $?"
  grep -h "\"LmkChatDone\"" "$R/serve-$A.log" > "$R/lmk-done-$A.jsonl" 2>/dev/null
  stop
done
