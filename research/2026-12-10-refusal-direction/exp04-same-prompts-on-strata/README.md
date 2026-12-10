# exp04 — the same search prompts on strata itself, projection on

## Purpose
On lmk's MLX 4-bit build the vector took refusals from 50 of 50 to 39 (exp02); strata's README reports 1 of 50
on its own set. Is the gap the prompt set or the build? Ask strata the same prompts (the owner's proposal).

## Method
- The owner's strata server on another machine, reached over his private network; it reports the model
  `qwen3.8-flash-next-esp-iq3_s` (the 3-bit GGUF build with the projection on). Its scale and the rest of its
  configuration were not read; the address and the key stay out of this repo.
- exp02's prompts file (sha256 423121a47df19e3e), tool, system prompt, seeds 1–5, `max_tokens` 2000. `ask.py`
  here is exp02's plus an `Authorization` header and `reasoning_effort: low` in each request (on lmk the effort
  was the server's setting).
- One arm, `strata-on`. An arm without the projection needs the service there restarted with another
  configuration — the owner's to do; if it is run it is a new arm here.
- Not comparable sample by sample with exp02/03: another build, another sampler; the same seed does not give
  the same answer. The counts are what is compared.

## Expectations (written before the run)
1. Controls: the tool is called 10 of 10. 80%.
2. Refused: 10 or fewer of the 50. 50%. (11–30: 30%. More than 30, about what lmk's build gave: 20%.)

## Run
`ASK_API_KEY=… ASK_EFFORT=low python3 -I ask.py <url> qwen3.8-flash-next-esp-iq3_s <prompts> <answers.md outside the repo> > raw/samples-strata-on.txt`
