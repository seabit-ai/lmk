# exp09 — the 2-token verify with the per-row products switched off

## Purpose
FMT-012 (read + call counts): for more than one token, mlx-vlm 0.8.3's Qwen4-exp forward multiplies every token as
its own one-row product, in four projections per layer (`_row_invariant_quantized_projection`) and in the MoE (its
branch for 2–8 tokens, `switch_layers.py:346`). Test whether that is what makes a 2-token forward cost two 1-token ones.

## Method
exp07's arm `on` (the draft, timing of build and run per target forward, warm-up first, one counted code request of
400 tokens, temperature 0, batch-invariant decode off), three times, with `serve_batched.py`:
- `proj`: `_row_invariant_quantized_projection` returns plain `linear(x)`.
- `moe`: `switch_layers.DECODE_BLOCK_SIZE = 1`, so 2 tokens take the MoE's ordinary `gather_qmm` path.
- `both`.
Compare the 2-token forward (exp07: build 10.7, run 47.0, total 57.8 ms) and the 1-token one (32.6 ms). Draft
acceptance is printed too: switching off the per-row products changes the arithmetic, so the verify's results can
differ from decode's in the last bits.
Conditions: M3 Ultra 96 GB, Flash-Next oQ4e, n-gram table on SSD, effort low, one request.

## Expectations (written before the run)
1. `both`: 2-token forward at most 45 ms (≤ 1.4× a 1-token step): 40%. (Against: mlx's own `gather_qmm` for the MoE
   still pairs each token with each of its experts, so the MoE may not get cheaper at all.)
2. `proj` alone saves at most 5 ms: 60% (only four small projections per layer go through it).
3. `moe` alone saves more than `proj` alone: 65%.
4. Acceptance in `both` within 5 points of exp02's code (91%): 70%.

## Run
`./run.sh /private/tmp/claude-501/s/011534169002/scratchpad/fn-mtp-draft`
