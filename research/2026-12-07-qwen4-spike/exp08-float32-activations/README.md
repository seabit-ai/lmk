# exp08: the same comparison with float32 activations — rounding amplified, or state lost?

Date 2026-12-07. Same setup as exp07 (mlx-vlm only, lmk's `.venv`, Qwen4 4-bit).

## Question

exp07: cut at 512, the very first layer's output at the last position differs from the
one-piece run by 0.4–0.5%, and the difference grows through the stack to about 40%.
bfloat16 has 8 bits of mantissa, so 0.4% is about one rounding step. Two readings:

- **Rounding, amplified.** Cutting the prompt changes the order of float operations;
  the model then makes discrete choices (which 8 of 256 experts, which 512 blocks) and
  a rounding step that flips one of them is no longer small.
- **State lost at the boundary.** Something that crosses a chunk boundary is stored or
  rebuilt less exactly than it is carried inside a chunk.

Under the first, raising activation precision makes the layer-0 difference fall by
orders of magnitude. Under the second, it stays.

## Method

exp07's `bisect.py` with one change: the token embeddings are computed first and passed
as `inputs_embeds` in float32, so activations run in float32 (weights stay 4-bit). The
script prints the dtype of the layer-0 output to confirm the precision actually held.
The 6,765-token prompt only: one piece twice, 2,048, 512.

## Expectations (written before the run)

| # | What | Expected | Confidence |
|---|---|---|---|
| 1 | float32 survives to the layer outputs | yes | medium — some module may cast back to bf16 |
| 2 | Layer 0, chunk 512, relative difference | falls from 5e-3 to below 1e-4: rounding | medium — the size matches bf16's step too well to be chance; against it, chunk 2,048 gave exactly 0 at layer 0 in exp07, which plain rounding does not explain |
| 3 | Full-vocabulary TV at chunk 512 | falls from 0.51 to below 0.05 | medium-low — amplification through discrete choices can keep it large even from a smaller seed |

## Results (2026-12-07; `raw/result.jsonl`)

| cut | layers 0–4 | layer 7 | layer 15 | layer 23 | layer 31 | layer 39 | TV | top token |
|---|---|---|---|---|---|---|---|---|
| one piece, again | 0 | 0 | 0 | 0 | 0 | 0 | 0 | `The` |
| 2,048 | 0.00000 | 0.00000 | 0.00002 | 0.00065 | 0.00305 | 0.0135 | 0.009 | `The` |
| 512 | 0.00000 | 0.00002 | 0.00036 | 0.00762 | 0.0572 | 0.154 | 0.43 | `</think>` |

| # | Expected | Got |
|---|---|---|
| 1 | float32 holds | yes |
| 2 | Layer 0 at 512 falls below 1e-4 | yes — 0 to five decimals: the layer-0 difference in exp07 was bf16 rounding |
| 3 | TV at 512 falls below 0.05 | **wrong: 0.43**, and the top token still changes. A difference that starts below 1e-5 still ends as a different answer |

So nothing is lost at a boundary in the early layers, and yet the outcome is the same.
Either the model amplifies any nudge this much (exp09), or a cut is special.
