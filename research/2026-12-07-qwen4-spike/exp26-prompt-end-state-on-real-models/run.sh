#!/bin/bash
# exp26: one temporary lmk per arm (port 1299, stopped by PID), exp25's probe. Arms <model>-<size>-<old|new>[-draft]:
# old = engine worktree .engine/mlx-engine-qwen4 (19005d2), new = .engine/mlx-engine with the prompt-end state.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$X/../../..; cd "$X" || exit 1
PY="$L/.venv/bin/python"
MODEL=$(ls -d ~/.cache/huggingface/hub/models--lmstudio-community--Qwen4-35B-A3B-MLX-4bit/snapshots/*/ | tail -1)
echo "lmk $(git -C "$L" rev-parse --short HEAD) old engine $(git -C "$L/.engine/mlx-engine-qwen4" rev-parse --short HEAD) new engine $(git -C "$L/.engine/mlx-engine" rev-parse --short HEAD)$(git -C "$L/.engine/mlx-engine" diff --quiet || echo +working-tree) $(date)" | tee -a raw/run.log
for arm in ${@:-27b-30k-old 27b-30k-new 27b-30k-new-draft q4-100k-new}; do
  [ -s "raw/probe-$arm.jsonl" ] && continue
  case $arm in
    27b-30k-old)       ENGINE=mlx-engine-qwen4; M="name: qwen3.8-27b-4bit, reasoning_effort: low"; SIZE=30000 ;;
    27b-30k-new)       ENGINE=mlx-engine;       M="name: qwen3.8-27b-4bit, reasoning_effort: low"; SIZE=30000 ;;
    27b-30k-new-draft) ENGINE=mlx-engine;       M="name: qwen3.8-27b-4bit, reasoning_effort: low, speculative_decoding: true, draft: mtp"; SIZE=30000 ;;
    q4-100k-old)       ENGINE=mlx-engine-qwen4; M="name: qwen4-35b-a3b-4bit"; SIZE=100000 ;;
    q4-100k-new)       ENGINE=mlx-engine;       M="name: qwen4-35b-a3b-4bit"; SIZE=100000 ;;
    # v2 = engine with the state taken one token before the prompt's end, evaluated after the trim (see README)
    27b-30k-v2)        ENGINE=mlx-engine;       M="name: qwen3.8-27b-4bit, reasoning_effort: low"; SIZE=30000 ;;
    27b-30k-v2-draft)  ENGINE=mlx-engine;       M="name: qwen3.8-27b-4bit, reasoning_effort: low, speculative_decoding: true, draft: mtp"; SIZE=30000 ;;
    q4-100k-v2)        ENGINE=mlx-engine;       M="name: qwen4-35b-a3b-4bit"; SIZE=100000 ;;
    # v3 = v2 with the going-back done on the generation thread (see README)
    27b-30k-v3)        ENGINE=mlx-engine;       M="name: qwen3.8-27b-4bit, reasoning_effort: low"; SIZE=30000 ;;
    27b-30k-v3-draft)  ENGINE=mlx-engine;       M="name: qwen3.8-27b-4bit, reasoning_effort: low, speculative_decoding: true, draft: mtp"; SIZE=30000 ;;
    q4-100k-v3)        ENGINE=mlx-engine;       M="name: qwen4-35b-a3b-4bit"; SIZE=100000 ;;
    q4-100k-v3-off)    ENGINE=mlx-engine;       M="name: qwen4-35b-a3b-4bit, thinking: false"; SIZE=100000 ;;  # exp25's `off` on the new engine: what the one-token final call costs
    q4-100k-old-off|q4-100k-old-off-b)  ENGINE=mlx-engine-qwen4; M="name: qwen4-35b-a3b-4bit, thinking: false"; SIZE=100000 ;;  # same-day baseline and repeats, to see the run-to-run spread
    q4-100k-v3-off-b|q4-100k-v3-off-c)  ENGINE=mlx-engine;       M="name: qwen4-35b-a3b-4bit, thinking: false"; SIZE=100000 ;;
    *) echo "unknown arm $arm"; continue ;;
  esac
  export PYTHONPATH="$L/.engine/$ENGINE:$L"
  HOME_T=$(mktemp -d /tmp/lmk-exp26-XXXX); mkdir -p "$HOME_T/cache" "$HOME_T/logs"; ln -s ~/.lmk/drafts "$HOME_T/drafts"
  printf 'model: {%s, kv_cache_bits: 16}\nlisten: {host: 127.0.0.1, port: 1299}\ncache: {dir: "%s/cache", max_size: 200G}\nrequests: {max_parallel: 1}\n' "$M" "$HOME_T" > "$HOME_T/config.yaml"
  LMK_HOME=$HOME_T "$PY" -P -m lmk serve >"raw/serve-$arm.log" 2>&1 &
  PID=$!
  for i in $(seq 1 150); do curl -sf http://127.0.0.1:1299/v1/models >/dev/null 2>&1 && break; kill -0 $PID 2>/dev/null || break; sleep 2; done
  ID=$(curl -s http://127.0.0.1:1299/v1/models | "$PY" -I -c 'import json,sys; print(json.load(sys.stdin)["data"][0]["id"])')
  "$PY" -I probe.py http://127.0.0.1:1299 "$ID" $SIZE >"raw/probe-$arm.jsonl" 2>"raw/probe-$arm.err"
  echo "$arm probe exit $? $(date +%T)" | tee -a raw/run.log
  kill $PID; wait $PID 2>/dev/null; grep LmkChatDone "raw/serve-$arm.log" > "raw/done-lines-$arm.jsonl"; rm -rf "$HOME_T"; sleep 3
done
sed -i '' "s#$HOME#\$HOME#g" raw/*
echo "done $(date)" | tee -a raw/run.log
