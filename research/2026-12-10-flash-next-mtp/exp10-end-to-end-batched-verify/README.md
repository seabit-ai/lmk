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

## Result (2026-12-10, run 22:32–22:48; one session)
| | `off` | `on` (draft) | `onproj` (draft, per-row projections off) |
|---|---|---|---|
| probe prose, decode median (min–max) | 30.8 (30.6–31.0) | 27.4 (25.1–28.7) | **36.3** (33.9–39.8) = 1.18× `off` |
| probe prose, accepted of drafted | – | 782 / 1,102 = 71% | 762 / 1,095 = 70% |
| probe code, decode median (min–max) | 32.7 (32.3–32.9) | 30.6 (30.1–31.5) | **43.3** (40.6–43.9) = 1.32× `off` |
| probe code, accepted of drafted | – | 2,179 / 2,396 = 91% | 2,141 / 2,383 = 90% |
| agent tasks, 3 rounds | 3 / 3 / 3 | 3 / 3 / 3 | 3 / 3 / 3 |
| agent tasks, accepted of drafted | – | 400 / 459 = 87% | 421 / 485 = 87% |
| `lmk bench` decode prose / code | 29.6 / 30.9 | 25.5 / 30.1 | 34.5 / 39.6 |
| `lmk bench` prefill | 684 tok/s | 699 | 712 |
| `lmk bench` answer | matches | matches | matches |
| probe answers identical to `off` | – | 0 of 8 | 0 of 8 |
| memory held | 76.1 GB | 77.8 GB | 77.8 GB |

### Against the expectations
1. `onproj` code ≥ 1.2×: **held** (1.32×). Prose ≥ 1.1×: **held** (1.18×). Slower anywhere: **no** (good side).
2. `on` slower than `off` in both: **held** (0.89×, 0.94×).
3. Acceptance within 5 points per category: **held** (70/71, 90/91, 87/87).
4. Agent tasks 3 of 3: **held**.
5. ≥ 2 of 8 answers identical to `off`: **missed** (0 of 8; `onproj` and `on` also 0 of 8 with each other).
6. Prefill within 10%: **held** (+4%).
The draft makes greedy text differ from plain decoding in every one of the 8 answers; whether that is a loss of
quality is not measured beyond the bench answer and the agent tasks, which are right.
