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

## Result (2026-12-10; 50 forwards of each size, after a warm-up)
Raw: `raw/timing-off.jsonl.1.txt` (1 token), `raw/timing-on.jsonl.2.txt` (2 tokens, verifies).
- Python calls per forward: 9,865 at 1 token, 16,696 at 2 tokens (1.69×); built-in calls (mlx ops and the like):
  4,061 → 7,393 (1.82×).
- The growth is mostly code that runs only for more than one token, not a loop over tokens. Called per 2-token
  forward and never per 1-token forward: `quantized_verifier.singleton_quantized_linear` 216, `supports_quantization`
  264, `_input_dims` 264, `fast_ops.exact_affine_switch_gate_up` 48, `exact_quantized_selected_linear` 48,
  `gated_delta_update_with_states` 36, cache recording (`record_speculative_states` 36, `record_speculative_window` 38).
  `language._row_invariant_quantized_projection`: 144 → 216.
- Read in mlx-vlm 0.8.3 (`qwen4_exp/language.py:44`, `models/quantized_verifier.py`): for an input of more than one
  token, `_row_invariant_quantized_projection` sends each projection through `singleton_quantized_linear`
  ("Fuse a runtime-sized batch while retaining singleton qmv arithmetic"): `gather_qmm` with every token as its own
  one-row product against the weight, so each token is multiplied exactly as a one-token step would multiply it.
  The MoE does the same per token (`exact_quantized_selected_linear`, `exact_affine_switch_gate_up`).
  That is the model's design for Qwen4-exp: a multi-token forward computes each token the way decode does.
  Not measured: that each row reads the weights again on the GPU (the reading of the kernel's behavior is mine).

### Against the expectations
1. A function's calls double inside one module: **partly** — what grows is mostly a different, per-row code path
   for more than one token, in every projection, not one module's loop.
2. Linear attention's Python loop: **missed** — the recording kernel (`gated_delta_update_with_states`) is used, not
   the fallback loop.
3. mlx op calls ≥ 1.5×: **held** (1.82×, counted as built-in calls).
