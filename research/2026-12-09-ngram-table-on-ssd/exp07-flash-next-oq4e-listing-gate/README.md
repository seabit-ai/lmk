# exp07 — Flash-Next oQ4e through the listing gate, n-gram table on SSD

## Purpose
exp06: the build answers, and three agent tasks are right 15 of 15 with thinking off. The gate for the README's
table is more than that: every integration test, with thinking off and on, and the tasks under the settings
the model's page would recommend. Which thinking setting goes on the page?

## Method
Same machine (M3 Ultra, 96 GB), same build (`Jundot/Qwen3.8-Flash-Next-oQ4e-mtp` @b1fed83), read from the
Hugging Face cache this time (no fresh copy: first-read cost was exp06's question). No draft model. The
resident lmk is stopped for the run.

1. `tests/test_itest_chat.py` with `LMK_ITEST_NGRAM_TABLE=ssd LMK_ITEST_THINKING=off`.
2. `tests/test_itest_persist.py`, table on SSD. Run as its own pytest process, not through `make itest`: the
   chat tests leave their engine loaded and this one loads the model again in a child process — two copies of
   70 GB do not fit.
3. `tests/test_itest_chat.py` with `LMK_ITEST_THINKING=on`.
4. A temporary lmk on port 1299, thinking on at the template's default effort (xhigh): exp12's three tasks,
   5 rounds, the model's own sampling.
5. The same with `reasoning_effort: low`.

## Expectations (written before the run)
1. Chat tests, thinking off: all pass or skip. 65%. (The template is not one lmk has a code renderer for; the
   tests about marker text in content and the template's corners are where I would look first.)
2. Persistence: passes. 85%.
3. Chat tests, thinking on: all pass or skip. 55%. (At xhigh the model may think past a test's token budget.)
4. Tasks at xhigh: at least 14 of 15. 65%. Tokens for a tool-call step: 150–600.
5. Tasks at low: at least 14 of 15. 70%. Fewer tokens a step than at xhigh: 80%.

## Baseline
exp06 (thinking off: 15 of 15). The listed Qwen4's gate: `research/2026-12-07-qwen4-spike/exp12-listing-gate`.

## Run
`./run.sh`
