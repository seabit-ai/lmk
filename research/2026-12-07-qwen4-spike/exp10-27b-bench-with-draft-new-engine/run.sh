#!/bin/bash
# exp10: `lmk bench` with the draft on against a temporary lmk on the re-fitted engine worktree; port 1299.
# The same arm as SMR exp06's "512" (config, seed), only the engine tree differs.
set -u
X=$(cd "$(dirname "$0")" && pwd); L=$X/../../..; cd "$X" || exit 1
ENGINE=${ENGINE:-$L/.engine/mlx-engine-qwen4}
MODEL=$(ls -d ~/.cache/huggingface/hub/models--lmstudio-community--Qwen3.8-27B-MLX-4bit/snapshots/*/ | tail -1)
SEED=20261101
echo "model $(basename "$MODEL") seed $SEED engine $(git -C "$ENGINE" rev-parse --short HEAD)$(git -C "$ENGINE" diff --quiet || echo +dirty) $(date)" | tee raw/run.log
HOME_T=$(mktemp -d /tmp/lmk-exp10-XXXX); mkdir -p "$HOME_T/cache" "$HOME_T/logs"
ln -s ~/.lmk/drafts "$HOME_T/drafts"   # reuse the built MTP head
cat > "$HOME_T/config.yaml" <<CFG
model:
  path: $MODEL
  reasoning_effort: low
  kv_cache_bits: 16
  speculative_decoding: true
  draft_weights: official
listen:
  host: 127.0.0.1
  port: 1299
cache:
  dir: $HOME_T/cache
  max_size: 20G
requests:
  max_parallel: 2
  max_queue: 16
  max_wait_seconds: 600
CFG
LMK_HOME=$HOME_T PYTHONPATH="$ENGINE:$L" "$L/.venv/bin/python" -P -m lmk serve >raw/serve.log 2>&1 &
PID=$!
for i in $(seq 1 120); do curl -sf http://127.0.0.1:1299/v1/models >/dev/null 2>&1 && break; sleep 2; done
curl -sf http://127.0.0.1:1299/v1/models >/dev/null || { echo "serve did not come up (pid $PID)" | tee -a raw/run.log; kill $PID; exit 1; }
echo "up after $((i*2))s $(date +%T)" | tee -a raw/run.log
LMK_HOME=$HOME_T PYTHONPATH="$ENGINE:$L" "$L/.venv/bin/python" -P -m lmk bench --url http://127.0.0.1:1299 --seed $SEED >raw/bench.txt 2>&1
echo "bench exit $? $(date +%T)" | tee -a raw/run.log
LMK_HOME=$HOME_T PYTHONPATH="$ENGINE:$L" "$L/.venv/bin/python" -P -m lmk status >raw/status.txt 2>&1
kill $PID; wait $PID 2>/dev/null; echo "stopped pid $PID $(date +%T)" | tee -a raw/run.log
# scrub the home directory out of the raw output (the repo is public)
sed -i '' "s#$HOME#\$HOME#g" raw/*.txt raw/*.log
