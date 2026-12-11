# exp01 — an agent session as the user feels it: strata vs lmk (Flash-Next) vs lmk (27B)

## Goal
The owner's question: on a 96 GB Mac, is there any reason to choose lmk over strata? Decode speed alone says no for
Flash-Next (70 against 37 tok/s, SOM-001, DSG-001). What a user of an agent feels is different: how long each step of a
long conversation waits, whether tool calls come back right, and what happens after the server restarts. lmk claims
its edge exactly there (a step starts in about a second, also after a reboot). This run measures it for three choices
a 96 GB user has.

## Arms (one after another, M3 Ultra 96 GB, one request at a time)
| arm | server | model | settings |
|---|---|---|---|
| `strata` | strata @ the commit in `raw/run.log` | Flash-Next IQ3_S | its setup's defaults for this Mac (MTP, `--spec 3 --spec-min-p 0.5`, 64k context), plus `reasoning_effort: low` in its config |
| `lmk-fn` | lmk at this branch | Flash-Next oQ4e | `ngram_table: ssd`, `reasoning_effort: low` (the model page's recommendation), no draft |
| `lmk-27b` | lmk at this branch | Qwen3.8 27B 4-bit | `reasoning_effort: low`, `speculative_decoding: true` (the model page's recommendation) |

## Method
For each arm: start the server, send one 1-token warm-up, then:
1. `tasks.py` (copied from Q4 exp12, unchanged): three agent tasks with tools × 5 rounds, the server's default sampling.
2. `session.py` phase a: a code-review agent reading lmk's own source (pinned to `main`).
   - Step 0 is the system prompt, the task and the README (~8k tokens).
   - Steps 1–8 each add one file as a tool result (1.5–6k tokens each), up to ~35k tokens.
   - Every request carries `tools` and is streamed, `max_tokens` 1500.
3. The server is stopped (SIGTERM) and started again.
4. `session.py` phase b: steps 9–10, continuing the same conversation (~45k tokens at the end).

Measured per step: time to the first streamed piece of any kind (reasoning, text or tool call), time to the end,
prompt / cached / completion tokens. lmk's own log lines (`LmkChatDone`) are kept for its cache figures.

## Expectations (written before the run)
1. All three arms get the tasks right: ≥ 14 of 15 each. Confidence: 70% (strata's tool-call path is untested by us).
2. Step 0 (a cold ~8k-token prompt), time to first piece: strata < lmk-fn < lmk-27b. Confidence: 75%. strata reports
   ~1,200 tok/s reading prompts on the M5 Max; lmk measured 675 (Flash-Next) and 331 (27B) on this machine.
3. Steps 1–8 (each adds 1.5–6k new tokens to a cached history): every arm waits roughly new tokens ÷ its prompt-reading
   rate, so strata waits least. Confidence: 60%.
4. **After the restart (step 9): lmk restores the history from disk and starts in a few seconds; strata reads the
   whole ~40k history again (tens of seconds).** Confidence: 70%. This is lmk's claimed edge; if strata also keeps its
   cache across a restart, it is gone.
5. Time to the end of a step, steps 1–8: strata shortest, because it decodes ~2× faster. Confidence: 70%.

## Run
`./run.sh` (all three arms), or `./run.sh <arm ...>`.
