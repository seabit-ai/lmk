# exp02 — Flash-Next's own MTP head, with the `reset(left_padding)` mismatch shimmed

## Purpose
exp01 stopped at the first request: the fork calls `drafter.model.reset(model, left_padding=...)`, the Qwen4-exp head's
`reset` has no such argument (FMT-002). Remove only that, and measure what exp01 meant to measure.

## Method
Same as exp01, one condition changed: `serve_mtp.py` here adds a shim that accepts `left_padding` and ignores it
(right only when one request runs at a time; the probe and the agent tasks run one at a time). Arm `on` only, same
split draft folder, same machine and config. The baseline is exp01's arm `off` (bench 29.2 prose / 29.1 code tok/s;
probe medians 30.4 prose / 31.6 code; agent tasks 3 of 3 rounds correct; 76.1 GB) — taken 20 minutes earlier on the
same machine, so a comparison, not a paired run.

## Expectations (written before the run; the earlier ones from exp01 are not repeated where nothing is learned)
1. No further error: the whole run (bench, probe, 3 task rounds) finishes with no HTTP 500. 45%. (The head's cache
   is not a batch cache, and the verify step was written for the Qwen3.5 head; a second mismatch is likely.)
2. `lmk bench` answer matches its reference with the draft on. 55%.
3. Acceptance (accepted of drafted): prose at least 50%: 50%. Code higher than prose: 65%. The agent tasks within 10
   points of prose: 55%.
4. Decode speed against exp01's `off` medians: code at least 1.2×: 35%. Prose at least 1.1×: 45%. Some category
   slower than `off`: 30%.
5. The 8 greedy answers equal exp01's `off` answers in at least 6: 55%.
6. Memory held at most 3 GB above `off` after the run. 70%.
If expectation 1 fails, the first error is the finding and the numbers behind it are not measured.

## Run
`./run.sh /private/tmp/claude-501/s/011534169002/scratchpad/fn-mtp-draft`

## Result (2026-12-10, run 20:37–20:44; Apple M3 Ultra 96 GB, Flash-Next oQ4e, thinking on / effort low, one request at a time)
Raw: `raw/`. Baseline: exp01 arm `off`, 20 minutes earlier (not a paired run).

| | off (exp01) | on (this run) |
|---|---|---|
| any HTTP 500 | – | none |
| `lmk bench` answer | matches | matches |
| `lmk bench` decode, prose / code | 29.2 / 29.1 tok/s | 23.9 / 26.3 tok/s (67% / 86% accepted) |
| probe prose, 4 requests: decode median (min–max) | 30.4 (28.2–30.5) | 25.3 (24.0–26.1) |
| probe prose: accepted of drafted | – | 782 of 1,102 = 71% |
| probe code, 4 requests: decode median (min–max) | 31.6 (31.3–31.7) | 29.4 (28.6–29.8) |
| probe code: accepted of drafted | – | 2,179 of 2,396 = 91% |
| agent tasks (with tools), 3 rounds | t1 3, t2 3, t3 3 | t1 3, t2 3, t3 3 |
| agent tasks: accepted of drafted | – | 409 of 467 = 88% |
| greedy answers identical to off, of 8 | – | **0** (token counts differ in 6 of 8) |
| memory held | 76.1 GB | 77.8 GB (+1.7 GB) |

The shim's "ignored" line never printed (`raw/serve-on.log`): `left_padding` was always None, as intended.

### Against the expectations
1. No further error: **held** (45%) — a surprise to the good side.
2. Bench answer matches: **held** (55%).
3. Acceptance: prose ≥50% **held** (71%); code above prose **held** (91 vs 71); agent tasks within 10 points of prose **missed** (88% vs 71%: 17 points above — on the side of the tasks being easier to draft, which I did not expect).
4. Speed: code ≥1.2×: **missed** (0.93×). Prose ≥1.1×: **missed** (0.83×). Some category slower than off: **held**, and it is every category (bench 0.82× / 0.90×; probe 0.83× / 0.93×).
5. ≥6 of 8 identical: **missed** (0 of 8). I did not repeat arm `off`, so I cannot say whether two greedy runs of `off` agree with each other; that is the missing control before reading anything into the 0.
6. Memory ≤ 3 GB above: **held** (+1.7 GB).

Acceptance is high and the draft is slower anyway. The drafted-token numbers above carry the conditions: block size is whatever
the fork picked (not recorded in this run), effort low, one request at a time. Cause of the slowdown is not measured here.
