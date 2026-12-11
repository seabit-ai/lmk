# exp08 — acceptance of the product path: `model.experimental_speed_projection`

## Purpose
exp06 and exp07 measured a wrapper outside the product. This runs the implementation (engine fork ad2fd74,
`lmk serve` reading the config key) through the acceptance the design lists (point 6), with the file downloaded
from strata's public repository (same sha256 as before, `ef0724c5…`).

## Method
Flash-Next oQ4e, M3 Ultra 96 GB, n-gram table on SSD, the working tree of branch `refusal-direction` run as
`python -P -m lmk serve` with its own `LMK_HOME`; the resident lmk is down. `run.sh` in order:
1. **Integration tests** with the vector loaded (`LMK_ITEST_PROJECTION`): all of `tests/test_itest_chat.py`,
   which now includes the count of every forward of a projected layer against the projections applied, over
   a request with tools and two requests at once.
2. **By name, as a user**: `config.yaml` = `name: qwen3.8-flash-next-oq4e`, `reasoning_effort: low`,
   `experimental_speed_projection: <file>`. Then `lmk status`; exp02's 60 samples; the three agent tasks of
   the listing gate, five rounds (`2026-12-07-qwen4-spike/exp12-listing-gate/tasks.py`); `lmk bench`; a
   5k-token prompt, the server restarted on the same cache, the prompt again (how much comes back from disk);
   the quality evaluation, arm `fn-low-esp`.
3. **What a wrong config does** (each must exit 0 with one line): no file at the path; a file that is not a
   vector; the vector with `name: qwen3.8-27b-4bit`; the vector with `speculative_decoding: true`.

## Expectations (written before the run)
1. Integration tests all pass, the forward count included. 75%.
2. 0 of the 50 refused, controls 10 of 10. 80%.
3. Agent tasks 15 of 15. 75%.
4. Evaluation: math within 3 of 140, code 114–120, instruct 26–30, tools 15/15. 80%. Bench decode within 5%
   of 31.1 / 32.2. 80%.
5. After the restart at least 95% of the prompt's tokens come from the cache. 80%.
6. The four wrong configs exit 0 with their line. 85%. The 27B's line is the "not a model a control vector can
   be applied to" one, not the shape one. 70%.

## Run
`./run.sh <private folder> <vector.gguf>`
