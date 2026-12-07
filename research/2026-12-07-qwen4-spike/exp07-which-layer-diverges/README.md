# exp07: at which layer does a chunked prefill part from an unchunked one?

Date 2026-12-07. M3 Ultra 96 GB. lmk's `.venv` at engine pin `c720f1e` (mlx 0.32.5,
mlx-vlm `d3effe6`). **mlx-vlm only — `mlx_engine` is never imported**, so neither
upstream's engine nor our fork's patches are in the computation.

## Question

The owner's: a causal model's output should not depend on how the prompt is cut, so is
exp05's result a bug, and where? exp05/06 measured the symptom through the engine.
This goes under the engine and looks for the first layer whose output differs.

## Method

`bisect.py`: load `lmstudio-community/Qwen4-35B-A3B-MLX-4bit` `6a3a6ed` with
`mlx_vlm.load`. Feed exp05's two prompts (1,465 and 6,765 tokens) through
`language_model.model` with a fresh `make_cache()`, cut four ways: one piece (twice —
the second is the noise floor), 2,048, 512. For every layer, take the hidden state at
the prompt's last position (the model's own `capture_layer_ids` hook, which returns the
mixed 2,048-wide state) and report the relative L2 distance from the first one-piece
run. Layers: 0 Gated DeltaNet, 1 Gated DeltaNet with the n-gram embedding, 2 Gated
DeltaNet, 3 sparse attention, then the pattern repeats (attention at 3, 7, 11, …).

## Expectations (written before the run)

| # | What | Expected | Confidence |
|---|---|---|---|
| 1 | One piece, run twice | identical or within 1e-6 | high |
| 2 | Chunked runs differ from one piece at all, at the mlx-vlm level | yes — otherwise the engine is doing it and exp04 (fork = upstream) would be a coincidence | medium-high |
| 3 | First layer to differ by more than 1e-3 | **layer 1** (the n-gram embedding: it looks back 2–3 tokens and convolves with kernel 4, so a chunk's first tokens are the natural place to lose context) | low — the alternatives are layer 0 (the recurrent layer itself) and layer 3 (attention); the 1.5k prompt differing at chunk 512 while under the sparse budget is what points me away from 3 |
| 4 | 2,048 differs less than 512 | yes | medium-high, from exp05/06 |

A difference that starts at a recurrent or embedding layer and is far above the noise
floor is a defect in how state crosses a chunk boundary. A difference that starts only
at an attention layer and only on the long prompt would instead be the discrete block
selection amplifying rounding — arguably by design.

## Results (2026-12-07; `raw/result.jsonl`)

Relative L2 distance from the one-piece run, last position, by layer (bf16 activations):

| prompt | cut | layer 0 | layer 1 | layer 3 | layer 15 | layer 31 | layer 39 | full-vocab TV | top token |
|---|---|---|---|---|---|---|---|---|---|
| either | one piece, again | 0 | 0 | 0 | 0 | 0 | 0 | 0 | `The` |
| 1,465 | 2,048 (one segment) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | `The` |
| 1,465 | 512 | 0.0041 | 0.0051 | 0.0068 | — | — | 0.357 | 0.024 | `The` |
| 6,765 | 2,048 | 0.0000 | 0.0029 | 0.0059 | 0.031 | 0.298 | 0.439 | 0.008 | `The` |
| 6,765 | 512 | 0.0052 | 0.0059 | 0.0088 | 0.035 | 0.219 | 0.451 | 0.513 | `</think>` |

| # | Expected | Got |
|---|---|---|
| 1 | One piece twice: identical | yes, exactly |
| 2 | The difference exists at the mlx-vlm level | **yes** — exp05's numbers reproduce without any engine (0.024, 0.008, 0.51) |
| 3 | First layer to differ: layer 1 | **wrong.** At 512 it is layer 0, a plain recurrent layer, by 0.4–0.5%; at 2,048 layer 0 is exact and layer 1 is first. No layer stands out: the difference grows smoothly, about 100-fold over the stack |
| 4 | 2,048 differs less than 512 | in output yes (TV 0.008 against 0.51); in the last layer's hidden state barely (0.44 against 0.45) |

0.4–0.5% is one rounding step of bfloat16. That and the smooth growth are what exp08 tests.
