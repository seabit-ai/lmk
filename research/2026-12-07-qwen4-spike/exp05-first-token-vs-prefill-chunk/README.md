# exp05: how far does the prefill chunk move the first token's distribution?

Date 2026-12-07. Same machine and venv as exp01; fork at `c720f1e`.

## Question

exp04 pinned exp03's different text on the prefill chunk (512 against 2,048). A
different greedy token can come from a near-tie flipped by float rounding, or from the
chunk changing what the model computes. Qwen4's sparse attention attends to a budget of
2,048 tokens; a 6.8k prompt is past that budget, a 1.5k prompt is not. If chunking
interacts with the sparse selection, the distribution should move far on the long
prompt and stay put on the short one. The 27B (dense attention) is the control.

Why it matters to lmk: the fork's default chunk is 512 for every model
(`docs/design/2026-11-01-prefill-chunk.md`), chosen for the 27B, where it cost under
1% of prefill speed and — implicitly — nothing in output.

## Method

`probe.py <model> <chunk>`: one process per (model, chunk), disk cache off, so nothing
is restored. Two prompts — exp01's system prompt with 80 rules (about 1.5k tokens) and
with 360 rules (about 6.8k) — each followed by exp01's question A, effort low. Generate
one token greedily with the engine's top log-probabilities (10, the engine's maximum). For each
(model, prompt): total-variation distance of the top-10 distribution at chunk 1,024
and 512 against chunk 2,048, with the mass outside the two top-10 sets as one bucket.

Models: `lmstudio-community/Qwen4-35B-A3B-MLX-4bit` `6a3a6ed`,
`lmstudio-community/Qwen3.8-27B-MLX-4bit` `6067b15`.

## Expectations (written before the run)

| # | What | Expected | Confidence |
|---|---|---|---|
| 1 | 27B, either prompt, 512 or 1,024 vs 2,048 | TV under 0.01, same top token | medium-high — dense attention; chunking only reorders float sums |
| 2 | Qwen4, 1.5k prompt | TV under 0.01 | medium — inside the attention budget, so nothing to select |
| 3 | Qwen4, 6.8k prompt, 512 vs 2,048 | TV above 0.05, different top token | medium — exp03/04 already show the greedy token flipping (`</think>` against `The`); what I do not know is whether that was a near-tie |
| 4 | Qwen4, 6.8k prompt, 1,024 vs 2,048 | between the two | low |

If 2 holds and 3 holds: chunking changes Qwen4's computation past the attention
budget, and the chunk is a quality setting for this model, not only a latency one.
If 3 fails (TV small): exp03's flip was a near-tie and the chunk is harmless.

## Results (2026-12-07; `raw/compare.txt`)

| model | prompt | chunk | top token (p) | runner-up p | TV vs 2,048 |
|---|---|---|---|---|---|
| Qwen3.8-27B | 1,478 | 1,024 / 512 | `The` | 0.0002 | 0.0001 / 0.0001 |
| Qwen3.8-27B | 6,778 | 1,024 / 512 | `The` | 0.0000 | 0.0000 / 0.0000 |
| Qwen4-35B-A3B | 1,465 | 1,024 | `The` | 0.0010 | 0.0039 |
| Qwen4-35B-A3B | 1,465 | 512 | `The` | 0.0235 | **0.0241** |
| Qwen4-35B-A3B | 6,765 | 1,024 | `The` (0.88) | 0.1194 | **0.1218** |
| Qwen4-35B-A3B | 6,765 | 512 | `</think>` (0.54) | 0.4724 | **0.5373** |

(The engine reports the chosen token's probability as 1.0000 under greedy in most
rows; the runner-up column and the TV are what carry the comparison.)

| # | Expected | Got |
|---|---|---|
| 1 | 27B: TV under 0.01 | yes — at most 0.0001 |
| 2 | Qwen4, 1.5k prompt: TV under 0.01 | **no at 512: 0.024**; yes at 1,024 (0.004). So the effect is not confined to prompts past 2,048 tokens — my reason for expecting it there was wrong or incomplete |
| 3 | Qwen4, 6.8k, 512: TV above 0.05, top token differs | yes — 0.54, and it was not a near-tie at 2,048 (runner-up 0.0012) |
| 4 | Qwen4, 6.8k, 1,024: in between | yes — 0.12 |

The prefill chunk changes what Qwen4 computes, by an amount that grows as the chunk
shrinks and as the prompt grows. On the 27B it changes nothing measurable. Why is not
established: I named the sparse-attention budget as a suspect before the run, and row 2
does not fit that story cleanly.
