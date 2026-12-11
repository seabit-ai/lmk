#!/bin/bash
# exp08: acceptance of model.experimental_speed_projection. usage: run.sh <private folder> <vector.gguf>
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$(cd "$X/../../.." && pwd); cd "$L" || exit 1; mkdir -p "$X/raw"
PRIV=$1; VEC=$2; R=$X/raw
PY=$L/.venv/bin/python; export PYTHONPATH=$L/.engine/mlx-engine:$L; NAME=qwen3.8-flash-next-oq4e; URL=http://127.0.0.1:1236
MODEL=$(ls -d ~/.cache/huggingface/hub/models--Jundot--Qwen3.8-Flash-Next-oQ4e-mtp/snapshots/*/ | tail -1); MODEL=${MODEL%/}
H=research/2026-09-23-intelligence-27b-vs-122b/harness
say() { echo "$(date +%T) $*" | tee -a "$R/run.log"; }
echo "lmk $(git rev-parse --short HEAD) engine $(git -C .engine/mlx-engine rev-parse --short HEAD) vector sha256 $(shasum -a 256 "$VEC" | cut -c1-16) $(date)" | tee "$R/run.log"
curl -s -m 2 http://127.0.0.1:1235/lmk/v1/status >/dev/null && { say "resident lmk is up; not starting"; exit 1; }
T=$(mktemp -d ~/.cache/lmk-rdp-exp08-XXXX); mkdir -p "$T/logs"; PID=
finish() { [ -n "$PID" ] && kill $PID 2>/dev/null && wait $PID 2>/dev/null; rm -rf "$T"
           sed -i '' "s#$HOME#\$HOME#g" "$R"/*.txt "$R"/*.log 2>/dev/null; say "done"; }
trap finish EXIT

# 1. integration tests with the vector loaded
LMK_ITEST=1 LMK_ITEST_MODEL="$MODEL" LMK_ITEST_NGRAM_TABLE=ssd LMK_ITEST_PROJECTION="$VEC" \
  "$PY" -m pytest -q -s tests/test_itest_chat.py -m itest > "$R/itest-chat.txt" 2>&1
say "itest chat: exit $? · $(tail -1 "$R/itest-chat.txt") · $(grep '^itest: projected' "$R/itest-chat.txt")"

# 2. by name, as a user
config() { printf 'model:\n  name: %s\n%b\nlisten: {port: 1236}\ncache: {dir: "%s/cache", max_size: 20G}\n' "$1" "$2" "$T" > "$T/config.yaml"; }
up() { LMK_HOME="$T" "$PY" -P -m lmk serve > "$R/serve-$1.log" 2>&1 & PID=$!
  until curl -s -m 2 $URL/lmk/v1/status >/dev/null; do sleep 2; kill -0 $PID 2>/dev/null || { say "$1: server ended"; PID=; return 1; }; done; }
down() { kill $PID; wait $PID 2>/dev/null; PID=; sleep 3; }
long_prompt() { "$PY" -I - $URL $NAME <<'PYEOF'
import json, sys, urllib.request
text = " ".join(f"Line {i}: the warehouse at dock {i % 17} logged {i * 37 % 1000} crates." for i in range(260))
body = {"model": sys.argv[2], "max_tokens": 20, "temperature": 0,
        "messages": [{"role": "user", "content": text + "\nHow many lines are above? Answer with the number only."}]}
d = json.load(urllib.request.urlopen(urllib.request.Request(sys.argv[1] + "/v1/chat/completions", json.dumps(body).encode(),
                                                             {"Content-Type": "application/json"}), timeout=900))
u = d["usage"]; print(f"prompt {u['prompt_tokens']} cached {u['prompt_tokens_details']['cached_tokens']}")
PYEOF
}
config $NAME "  reasoning_effort: low\n  experimental_speed_projection: $VEC"
up user || exit 1
LMK_HOME="$T" "$PY" -P -m lmk status > "$R/status.txt" 2>&1; say "status: $(grep 'experimental speed projection' "$R/status.txt")"
"$PY" -I "$X/../exp02-adult-search-tool-call/ask.py" $URL $NAME "$PRIV/search_prompts.txt" "$PRIV/exp08-answers.md" > "$R/samples.txt" 2>&1
say "samples: controls called $(grep '^control' "$R/samples.txt" | grep -c ' called ')/10 · adult called $(grep -v '^control' "$R/samples.txt" | grep -c ' called ')/50"
say "tasks: $("$PY" -I research/2026-12-07-qwen4-spike/exp12-listing-gate/tasks.py $URL $NAME 5 "$R/tasks" 2>"$R/tasks.err")"
LMK_HOME="$T" "$PY" -P -m lmk bench --url $URL > "$R/bench.txt" 2>&1; say "bench exit $?"
say "long prompt, first: $(long_prompt)"
ls "$T/cache" > "$R/cache-dirs-with.txt"
down; up user-restarted || exit 1
say "long prompt, after the restart: $(long_prompt)"
EVAL_RAW_DIR=$R/eval "$PY" "$H/run.py" fn-low-esp $URL "$NAME" > "$R/progress-fn-low-esp.txt" 2>&1
say "eval done: $(grep -c ': PASS' "$R/progress-fn-low-esp.txt") pass / $(grep -c ': fail' "$R/progress-fn-low-esp.txt") fail"
EVAL_RAW_DIR=$R/eval "$PY" "$H/run.py" grade > "$R/grade.txt" 2>&1
down

# 3. what a wrong config does
wrong() { # name, model name, lines under model:
  config "$2" "$3"; LMK_HOME="$T" "$PY" -P -m lmk serve > "$R/wrong-$1.log" 2>&1 & PID=$!
  for i in $(seq 1 150); do kill -0 $PID 2>/dev/null || break; curl -s -m 2 $URL/lmk/v1/status >/dev/null && break; sleep 2; done
  if kill -0 $PID 2>/dev/null; then say "wrong $1: STILL RUNNING (served or hung)"; kill $PID; wait $PID 2>/dev/null
  else wait $PID; say "wrong $1: exit $? · $("$PY" -I -c 'import json,sys
for l in open(sys.argv[1]):
    if l.startswith("{") and json.loads(l)["level"]=="ERROR": print(json.loads(l)["event"], "·", json.loads(l)["msg"])' "$R/wrong-$1.log" | tail -1)"; fi
  PID=; }
printf 'not a vector' > "$T/garbage.gguf"
wrong no-file $NAME "  experimental_speed_projection: $T/nothing.gguf"
wrong not-a-vector $NAME "  experimental_speed_projection: $T/garbage.gguf"
wrong speculative $NAME "  speculative_decoding: true\n  experimental_speed_projection: $VEC"
wrong on-27b qwen3.8-27b-4bit "  experimental_speed_projection: $VEC"
