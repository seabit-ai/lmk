#!/bin/bash
# exp07: two temporary lmk servers on port 1299, one after the other, sharing one cache directory. The first runs
# main's code (a worktree: no Qwen4 renderer registered, so the template path), the second this branch's.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$(cd "$X/../../.." && pwd); cd "$X" || exit 1
ENGINE=$L/.engine/mlx-engine; PY="$L/.venv/bin/python"; URL=http://127.0.0.1:1299
MODEL=$(ls -d ~/.cache/huggingface/hub/models--lmstudio-community--Qwen4-35B-A3B-MLX-4bit/snapshots/*/ | tail -1)
WT=$(mktemp -d /tmp/lmk-exp07-main-XXXX); git -C "$L" worktree add -q --detach "$WT" main
HOME_T=$(mktemp -d /tmp/lmk-exp07-XXXX); mkdir -p "$HOME_T/cache" "$HOME_T/logs"
{ echo "model:"; echo "  path: $MODEL"; echo "  thinking: false"
  printf 'listen:\n  host: 127.0.0.1\n  port: 1299\ncache:\n  dir: %s/cache\n  max_size: 20G\n' "$HOME_T"; } > "$HOME_T/config.yaml"
echo "branch $(git -C "$L" rev-parse --short HEAD) main $(git -C "$WT" rev-parse --short HEAD) engine $(git -C "$ENGINE" rev-parse --short HEAD) $(date)" | tee raw/run.log
serve() {  # serve <name> <code dir>
  PYTHONPATH="$ENGINE:$2" LMK_HOME=$HOME_T "$PY" -P -m lmk serve >"raw/serve-$1.log" 2>&1 &
  PID=$!
  for i in $(seq 1 150); do curl -sf $URL/v1/models >/dev/null 2>&1 && break; kill -0 $PID 2>/dev/null || break; sleep 2; done
  curl -sf $URL/v1/models >/dev/null || { echo "$1: did not come up" | tee -a raw/run.log; exit 1; }
  grep -h '"LmkPromptRenderer"' "raw/serve-$1.log" | tail -1 | cut -c1-200 | tee -a raw/run.log
}
serve template "$WT"
"$PY" -I probe.py template-1 $URL raw/serve-template.log | tee raw/result.txt
"$PY" -I probe.py template-2 $URL raw/serve-template.log | tee -a raw/result.txt
kill $PID; wait $PID 2>/dev/null
serve code "$L"
"$PY" -I probe.py code-1 $URL raw/serve-code.log | tee -a raw/result.txt
"$PY" -I probe.py code-2 $URL raw/serve-code.log | tee -a raw/result.txt
ID=$(curl -s $URL/v1/models | "$PY" -I -c 'import json,sys; print(json.load(sys.stdin)["data"][0]["id"])')
echo "tasks: $("$PY" -I "$L/research/2026-12-07-qwen4-spike/exp12-listing-gate/tasks.py" $URL "$ID" 5 raw/tasks 2>raw/tasks.err)" | tee -a raw/run.log
PYTHONPATH="$ENGINE:$L" LMK_HOME=$HOME_T "$PY" -P -m lmk status > raw/status-code.txt 2>&1
kill $PID; wait $PID 2>/dev/null
git -C "$L" worktree remove --force "$WT"; rm -rf "$HOME_T"
sed -i '' -e "s#$HOME#\$HOME#g" raw/*
echo "done $(date +%T)" | tee -a raw/run.log
