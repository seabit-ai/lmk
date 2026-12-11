# exp10 — end to end: the draft with the per-row projections off

## Purpose
exp09 (FMT-013): with `_row_invariant_quantized_projection` made a plain `linear(x)`, a 2-token verify takes about 41
instead of 58 ms (instrumented), and a draft round would yield ≈ 43 tok/s against 31–33 without the draft. Measure it
as a user would see it, and what it does to answers and agent tasks.

## Method
One session, same config as exp01 (Flash-Next oQ4e, n-gram table on SSD, effort low, M3 Ultra 96 GB), no timing
instrumentation, batch-invariant decode on as in use. Three arms with `serve_e2e.py`:
- `off`: no draft (as exp01/03 `off`).
- `on`: the draft as exp02.
- `onproj`: the draft, and the per-row projections off. This also changes the prompt reads (any forward of more than
  one token), so `lmk bench`'s prefill can move too.
Per arm as exp01: `lmk bench`, the probe (4 prose + 4 code at temperature 0, acceptance per category), 3 rounds of
the agent tasks (acceptance around them), memory.

## Expectations (written before the run)
1. `onproj` decode faster than `off`: code median at least 1.2×: 55%; prose at least 1.1×: 45%; slower in any
   category: 20%.
2. `on` slower than `off` in both categories, as exp02: 85%.
3. `onproj` acceptance within 5 points of `on`'s, per category: 60%.
4. `onproj` agent tasks 3 of 3 on all three: 80%.
5. `onproj` probe answers identical to `off` in at least 2 of 8: 25%. (Greedy output with the draft already differs
   from plain decoding, FMT-005.)
6. `onproj` bench prefill within 10% of `off`: 60%.

## Run
`./run.sh /private/tmp/claude-501/s/011534169002/scratchpad/fn-mtp-draft`
