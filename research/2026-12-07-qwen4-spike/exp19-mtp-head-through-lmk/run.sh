#!/bin/bash
# exp19: `lmk bench`, then a two-step tools chat, on Qwen4 with and without its MTP head as the draft. One temporary
# lmk per arm (port 1299, stopped by PID); the engine is the worktree .engine/mlx-engine-qwen4.
# usage: run.sh [arm ...]; an arm whose raw/bench-<arm>.txt exists is skipped.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$X/../../..; cd "$X" || exit 1
PY="$L/.venv/bin/python"; export PYTHONPATH="$L/.engine/mlx-engine-qwen4:$L"
HEADS=~/.cache/lmk-research
echo "lmk $(git -C "$L" rev-parse --short HEAD) engine $(git -C "$L/.engine/mlx-engine-qwen4" rev-parse --short HEAD)$(git -C "$L/.engine/mlx-engine-qwen4" diff --quiet || echo '+dirty') $(date)" | tee -a raw/run.log
arm() {  # arm name, extra model lines...
  name=$1; shift
  [ -s "raw/bench-$name.txt" ] && return
  HOME_T=$(mktemp -d /tmp/lmk-exp19-XXXX); mkdir -p "$HOME_T/cache" "$HOME_T/logs" "$HOME_T/drafts"
  { echo "model:"; echo "  repo: lmstudio-community/Qwen4-35B-A3B-MLX-4bit"; echo "  thinking: false"; echo "  kv_cache_bits: 16"
    for line in "$@"; do echo "  $line"; done
    printf 'listen:\n  host: 127.0.0.1\n  port: 1299\ncache:\n  dir: %s/cache\n  max_size: 20G\n' "$HOME_T"; } > "$HOME_T/config.yaml"
  LMK_HOME=$HOME_T "$PY" -P -m lmk serve >"raw/serve-$name.log" 2>&1 &
  PID=$!
  for i in $(seq 1 300); do curl -sf http://127.0.0.1:1299/v1/models >/dev/null 2>&1 && break; kill -0 $PID 2>/dev/null || break; sleep 2; done
  if curl -sf http://127.0.0.1:1299/v1/models >/dev/null; then
    LMK_HOME=$HOME_T "$PY" -P -m lmk bench --url http://127.0.0.1:1299 --seed 20261207 >"raw/bench-$name.txt" 2>&1
    echo "$name bench exit $?: $(grep '^| Apple' "raw/bench-$name.txt" | cut -d'|' -f6-8)" | tee -a raw/run.log
    curl -s http://127.0.0.1:1299/lmk/v1/status > "raw/status-after-bench-$name.json"
    "$PY" -I tools_chat.py http://127.0.0.1:1299 > "raw/tools-$name.txt" 2>&1
    echo "$name tools: $(grep '^draft after' "raw/tools-$name.txt" | tail -1 | cut -c1-200)" | tee -a raw/run.log
  else
    echo "$name: did not come up: $(tail -1 "raw/serve-$name.log" | cut -c1-300)" | tee -a raw/run.log
  fi
  kill $PID 2>/dev/null; wait $PID 2>/dev/null; rm -rf "$HOME_T"; sleep 3
}
for a in ${@:-nodraft mtp-bf16 mtp-4bit}; do
  case $a in
    nodraft)  arm $a ;;
    mtp-bf16) arm $a "speculative_decoding: true" "draft_weights: $HEADS/qwen4-35b-a3b-mtp-bf16" ;;
    mtp-4bit) arm $a "speculative_decoding: true" "draft_weights: $HEADS/qwen4-35b-a3b-mtp-4bit" ;;
    mtp-bf16-t[0-9]*) arm $a "speculative_decoding: true" "draft_weights: $HEADS/qwen4-35b-a3b-mtp-bf16" "draft_tokens: ${a##*-t}" ;;
    mtp-4bit-t[0-9]*) arm $a "speculative_decoding: true" "draft_weights: $HEADS/qwen4-35b-a3b-mtp-4bit" "draft_tokens: ${a##*-t}" ;;
    *) echo "unknown arm $a" ;;
  esac
done
sed -i '' "s#$HOME#\$HOME#g" raw/*
echo "done $(date)" | tee -a raw/run.log
