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
