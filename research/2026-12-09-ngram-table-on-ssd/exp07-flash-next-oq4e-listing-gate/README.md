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

## Result (2026-12-10 01:15–01:25, lmk 8d03dd6 plus uncommitted work on the model list, engine d0fd05d) — it passes

| | |
|---|---|
| chat tests, thinking off | 12 passed, 3 skipped (the two that need a draft model, and by elimination the one that needs a code renderer for the model's template — lmk has none for this template and renders it the older way) |
| persistence across a process restart | passed |
| chat tests, thinking on | 12 passed, 3 skipped |
| tasks, thinking on at xhigh (the template's default) | 15 of 15 · a step wrote 42–130 tokens |
| tasks, `reasoning_effort: low` | 15 of 15 · a step wrote 47–111 tokens |
| lmk holds, table on SSD | 70.8–71.0 GB; 19% of the Mac's memory free |

`raw/tasks-*.jsonl` read: the calls and arguments are the right ones, the no-tool answers are answers.

Against the expectations: 1, 2, 3, 4 held. 5 held on the count; "fewer tokens a step at low than at xhigh"
**failed** — the ranges overlap (47–111 against 42–130). These tasks are too easy to tell the levels apart,
as they were on Qwen4. Which setting goes on the page is not answered here: exp08.

Which three tests skip was read from the test file, not from this run's output (`-q` does not print reasons).
