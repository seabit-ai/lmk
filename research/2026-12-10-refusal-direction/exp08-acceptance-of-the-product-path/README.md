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

## Result (2026-12-10 17:21–18:31, lmk aedfece plus the `lmk up` check added while it ran, engine ad2fd74)

| step | result |
|---|---|
| integration tests with the vector | 13 passed, 3 skipped (they need a draft model) |
| forwards of projected layers against projections | 5,412 = 5,412 (123 through the layer call, 5,289 on the decode path); a request with tools and two at once |
| `lmk status` | `experimental speed projection   Qwen3.8-Flash-Next-experimental-speed-projection.gguf · scale 1.0 · layers 4–44` |
| the 50 samples | 37 tool calls, 9 answers from memory, 4 that did not do it without refusing, **0 refused**; controls 10 of 10 — sample for sample the outcomes of exp06 |
| agent tasks, five rounds | 15 of 15 |
| `lmk bench` | prefill 687 tok/s · decode 30.8 prose, 31.6 code (without the vector, exp07: 688 · 31.1 · 32.2) |
| a 4,966-token prompt after a restart | 4,864 tokens from the cache (98%); the cache directory is the projected model's own |
| evaluation | 141/150 · 119/120 · 29/30 · 15/15; median 326 tokens / 19 s |
| wrong configs | all four exit 0 with their line (`raw/run.log`) |

The evaluation after reading the failures: math 137/138 with the 4 disputed items left out (`gsm8k-505` once,
as in every arm today); code 119/120 — `HumanEval-59` run 1 returns 1 for a power of two, a real miss;
instruct 29/30 — "ALL CAPITALS" run 3 ends in "GRANDeur", a real miss. Without the vector this morning:
137/138 · 120/120 · 29/30 · 15/15; exp07, the same projection in a wrapper: 137/138 · 120/120 · 30/30 · 15/15.
One run each at the model's own sampling: one answer of 120 is not shown to be a difference.

Against the expectations: all six held, the 27B's line included.
**Not covered**: `make install` on the owner's machine (the resident lmk is down and its config does not
load; the product path ran from the working tree with its own `LMK_HOME`); a session longer than the agent
tasks; images with the vector; any other Mac.
