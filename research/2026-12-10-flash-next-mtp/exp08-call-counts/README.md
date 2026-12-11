# exp08 — which calls happen per token

## Purpose
exp07 (FMT-011): building a forward takes 5.8 ms at 1 token and 10.7 at 2; running it 26.8 and 47.0. Some part of the
forward loops over tokens. Count, per forward, the calls of every Python function and mlx op, at 1 and 2 tokens.

## Method
`serve_profile.py`: cProfile around the build of 50 target forwards of each size, after a warm-up request
(batch-invariant decode off, as exp05/07). Arm `off`: 1-token steps; arm `on`: 2-token verifies. Output: calls per
forward, cumulative and own ms per forward, per function (`raw/timing-*.jsonl.{1,2}.txt`). Call counts are exact;
times under cProfile are inflated.

## Expectations (written before the run)
1. Some function's calls per forward double (or more) from 1 to 2 tokens, inside one module of the model: 70%.
2. That module is the linear attention (gated delta recurrence, 36 layers; mlx-vlm has a Python loop over tokens
   in its fallback `gated_delta_ops` / `_gated_delta_with_states_ops`): 35%.
3. The total count of mlx op calls per forward grows by at least 1.5×: 50%.

## Run
`./run.sh /private/tmp/claude-501/s/011534169002/scratchpad/fn-mtp-draft`
