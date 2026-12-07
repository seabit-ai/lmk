# exp04: the fork with a 2,048-token prefill chunk — is exp03's different text the chunk, or the merge?

Date 2026-12-07. Same machine, model, venv as exp01/exp03.

## Question

exp03 (fork `c720f1e`, chunk 512) produced different greedy text from exp01 (upstream,
chunk 2,048) on every step behind the 6.8k-token prompt: A-cold answered without
thinking (3 tokens) where upstream thought for 99. The short-prompt steps (decode,
tools) matched token for token. Two candidate causes: the chunk size changes the
arithmetic of the long prefill, or the merged fork computes something differently.

## Method

exp01's `spike.py` with one change: `load_model(..., prefill_step_size=2048)`.
Fork at `c720f1e`. Compare text with exp01 run 2 (upstream, 2,048) and exp03 (fork, 512).

## Expectations (written before the run)

| # | What | Expected | Confidence |
|---|---|---|---|
| 1 | Text on all seven generating steps | identical to exp01 run 2 | medium-high — greedy, same weights, same chunking; the fork's sampler does not draw under greedy |
| 2 | If 1 holds: the 512-vs-2,048 difference is real and is the chunk | then the next question is how large it is in logits, not whether it exists | — |

If 1 fails, the merge changed the computation and nothing else proceeds until it is found.

## Results (2026-12-07; `raw/`)

| # | What | Expected | Got |
|---|---|---|---|
| 1 | Text identical to exp01 run 2 on all seven generating steps | yes | **yes, all seven** |

So the merged fork computes what upstream computes when it cuts the prompt the same
way, and exp03's different text is the 512 chunk. Cold prefill at 2,048 on the fork:
1,547 tok/s (upstream 1,604, fork at 512: 1,305; single runs).
