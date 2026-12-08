#!/bin/bash
# exp18: `lmk bench` for every listed model on the engine 0.8.0 will ship (ENGINE_COMMIT), one temporary lmk per
# arm (port 1299, stopped by PID). usage: run.sh [arm ...]; an arm whose raw/bench-<arm>.txt exists is skipped.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$X/../../..; cd "$X" || exit 1
PY="$L/.venv/bin/python"; export PYTHONPATH="$L/.engine/mlx-engine:$L"
echo "lmk $(git -C "$L" rev-parse --short HEAD) engine $(git -C "$L/.engine/mlx-engine" rev-parse --short HEAD) $(date)" | tee -a raw/run.log
arm() {  # arm name, model name, extra model lines...
  name=$1; model=$2; shift 2
  [ -s "raw/bench-$name.txt" ] && return
  HOME_T=$(mktemp -d /tmp/lmk-exp18-XXXX); mkdir -p "$HOME_T/cache" "$HOME_T/logs"; ln -s ~/.lmk/drafts "$HOME_T/drafts"
  { echo "model:"; echo "  name: $model"; for line in "$@"; do echo "  $line"; done
    printf 'listen:\n  host: 127.0.0.1\n  port: 1299\ncache:\n  dir: %s/cache\n  max_size: 20G\n' "$HOME_T"; } > "$HOME_T/config.yaml"
  LMK_HOME=$HOME_T "$PY" -P -m lmk serve >"raw/serve-$name.log" 2>&1 &
  PID=$!
  for i in $(seq 1 300); do curl -sf http://127.0.0.1:1299/v1/models >/dev/null 2>&1 && break; kill -0 $PID 2>/dev/null || break; sleep 2; done
  if curl -sf http://127.0.0.1:1299/v1/models >/dev/null; then
    LMK_HOME=$HOME_T "$PY" -P -m lmk bench --url http://127.0.0.1:1299 --seed 20261207 >"raw/bench-$name.txt" 2>&1
    echo "$name bench exit $?: $(grep '^| Apple' "raw/bench-$name.txt" | cut -d'|' -f6-8)" | tee -a raw/run.log
  else
    echo "$name: did not come up: $(tail -1 "raw/serve-$name.log" | cut -c1-200)" | tee -a raw/run.log
  fi
  kill $PID 2>/dev/null; wait $PID 2>/dev/null; rm -rf "$HOME_T"; sleep 3
}
for a in ${@:-27b-4bit 27b-4bit-draft 27b-4bit-kv8-draft 27b-5bit 27b-6bit 27b-8bit gemma-e4b gemma-26b gemma-31b 122b-48gb 122b-4bit}; do
  case $a in
    27b-4bit)           arm $a qwen3.8-27b-4bit "reasoning_effort: low" ;;
    27b-4bit-draft)     arm $a qwen3.8-27b-4bit "reasoning_effort: low" "speculative_decoding: true" ;;
    27b-4bit-kv8-draft) arm $a qwen3.8-27b-4bit "reasoning_effort: low" "speculative_decoding: true" "kv_cache_bits: 8" ;;
    27b-5bit)  arm $a qwen3.8-27b-5bit "reasoning_effort: low" ;;
    27b-6bit)  arm $a qwen3.8-27b-6bit "reasoning_effort: low" ;;
    27b-8bit)  arm $a qwen3.8-27b-8bit "reasoning_effort: low" ;;
    gemma-e4b) arm $a gemma-4-e4b-4bit ;;
    gemma-26b) arm $a gemma-4-26b-a4b-4bit ;;
    gemma-31b) arm $a gemma-4-31b-4bit ;;
    122b-48gb) arm $a qwen3.5-122b-a10b-48gb ;;
    122b-4bit) arm $a qwen3.5-122b-a10b-4bit ;;
    122b-4bit-canary2048) arm $a qwen3.5-122b-a10b-4bit ;;   # rerun after lmk's canary budget went from 512 to 2,048 tokens
    *) echo "unknown arm $a" ;;
  esac
done
sed -i '' "s#$HOME#\$HOME#g" raw/*
echo "done $(date)" | tee -a raw/run.log
