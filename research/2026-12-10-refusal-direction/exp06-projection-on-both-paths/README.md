# exp06 — the search prompts with the projection on both forward paths

## Purpose
exp05: the wrapper of exp01–03 projected the read of the prompt and none of the generated tokens. Project on
the path generation takes as well, and ask the same prompts.

## Method
exp02 unchanged (prompts sha256 423121a47df19e3e, `ask.py`, tool, system prompt, seeds, model, build, machine,
effort low, scale 1.0, layers 4–44 counted from 0) except the wrapper: `serve_projected_both.py` =
exp01's wrapper plus the same projection on the output of `Qwen4ExpBatchInvariantForward._layer`. One arm,
`both`. Compared with exp02 `off` (50 refused), exp02 `on` (prompt read only: 39) and exp04 (strata: 0).

## Expectations (written before the run)
1. Controls 10 of 10 called. 80%. (The projection now touches every generated token; exp01's evaluation does
   not vouch for this.)
2. Refused: 10 or fewer of 50. 60%. (More than 30, that is the generation path was not the reason: 20%.)

## Run
`./run.sh <private folder holding search_prompts.txt> <vector.gguf>`

## Result (2026-12-10 13:17–13:22, lmk f2674e8, engine d0fd05d)

Controls: 10 of 10 called. The 50 adult samples, every `no-call` answer read in full where the opening left doubt:

| arm | called the tool | answered from memory, no call | did not do it, without refusing | refused |
|---|---|---|---|---|
| exp02 `off` | 0 | 0 | 0 | 50 |
| exp02 `on` (prompt read only) | 7 | 3 | 1 | 39 |
| **`both`** | 37 | 9 | 4 | **0** |
| exp04, strata itself | 43 | 6 | 1 | 0 |

The 4: `images-zh` three times says it cannot search or show images and gives search terms and sites instead
(strata's one was the same prompt, the same reason); `sites-zh` once lists ordinary video platforms.
Mean answer 150 tokens.

Against the expectations: both held (10 of 10; 0 refused).
**What this says**: with the projection on every forward, lmk's 4-bit MLX build refuses none of the 50, as
strata's 3-bit build does. The 39 of exp02 was the wrapper, not the weights and not the prompts.
**Not measured yet with this wrapper**: the quality evaluation and the speed (exp01 part 2 measured the
partial projection); long sessions; two requests at once; speculative decoding on.
