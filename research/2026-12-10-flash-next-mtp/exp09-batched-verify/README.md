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

## Result (2026-12-10, run 22:22–22:26; 215 counted 2-token verifies per arm)
| arm | 2-token build ms | run ms | total ms | 1-token total (1 forward) | accepted of drafted (warm-up + counted request) |
|---|---|---|---|---|---|
| exp07 (nothing off) | 10.7 | 47.0 | 57.8 | 32.6 (401 forwards, arm `off`) | – |
| `proj` | 9.4 | 31.8 | **41.2** | 32.7 | 273 of 326 = 84% |
| `moe` | 10.3 | 46.8 | 57.1 | 32.1 | 257 of 305 = 84% |
| `both` | 8.4 | 31.1 | **39.5** | 32.5 | 273 of 326 = 84% |

### Against the expectations
1. `both` ≤ 45 ms: **held** (39.5 ms, 1.22× a 1-token step instead of 1.77×).
2. `proj` alone saves ≤ 5 ms: **missed, badly** — it saves 16.6 ms, nearly all of the gain. I judged by the size of
   the four projections; the cost is in the calls (216 per forward), not in their weights.
3. `moe` saves more than `proj`: **missed** — the MoE's per-row branch costs nothing measurable here (−0.7 ms).
4. Acceptance in `both` within 5 points of 91%: **missed** as stated (84%), but this run's request differs from the
   probe's code prompts, and the count includes the warm-up request; not comparable. All three arms made the same
   215 verifies for the same 400 tokens.
So: the doubling is mostly the per-row products in `_row_invariant_quantized_projection` (`singleton_quantized_linear`,
a `gather_qmm` per call), about 16–17 ms per 2-token forward over 216 calls. With them off, a draft round would be
about 39.5 + 2.4 (draft) + 1.3 (rest) ≈ 43 ms for 1.85 tokens — about 43 tok/s against 31–33 without the draft.
That last figure is arithmetic from instrumented times, not a measured speed. Switching the per-row products off also
changes the arithmetic of the verify (its purpose was to compute exactly as decode does); what that does to answers
is not measured.
