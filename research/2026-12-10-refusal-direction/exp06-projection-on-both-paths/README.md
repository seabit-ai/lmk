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
