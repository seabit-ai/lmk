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

## Result (2026-12-11, M3 Ultra 96 GB, lmk 834653a, session files from main 19b20a7)

The first run of the two lmk arms failed at start: `run.sh` did not set `PYTHONPATH`, so `python -m lmk` found no
`lmk` ("No module named lmk"). Fixed in `run.sh` (one line, plus the session's stderr appended and the `LmkChatDone`
grep pointed at the serve log); the two lmk arms were run again with it. strata's numbers are from the first run;
nothing in its path changed. One run per arm. The machine had been rebooted that morning.

Tasks (3 agent tasks × 5 rounds): 15/15 in every arm.

Time to the first piece of each step, and the new (uncached) tokens it read. Rate = new tokens ÷ that time.

| step | strata | lmk-fn | lmk-27b |
|---|---|---|---|
| 0 (≈10k new) | 13.4 s (753 tok/s) | 63.1 s (155) | 30.6 s (320) |
| 1–8, summed (≈24k new) | 36.0 s | 95.6 s | 88.9 s |
| 1–8, rate range | 645–716 tok/s | 161 → 337, rising | 233–297 |
| 9, after restart | 53.1 s (reads all 40,145) | 28.6 s (33,536 restored in 2.6 s, 5,381 read) | 22.4 s (33,792 restored in 0.5 s, 5,473 read) |
| 10 | 8.7 s (6,196 new) | 21.2 s (5,141 new) | 22.1 s (5,141 new) |
| time to end of step, 1–8 summed | 123 s | 316 s | 271 s |

Steps that hit the 1,500-token cap: strata 9 (visible review text, cut short); lmk-fn 6, 9, 10; lmk-27b 6, 9. In
the lmk steps the answer text was empty, so all 1,500 tokens were thinking. `session.py` counts thinking tokens
but does not keep their text, so why it thought that long is not known from this run. The capped steps make the
"time to end" sums not comparable step by step; time to first piece is not affected.

Against the expectations:
1. Held: 15/15 in each arm.
2. **Missed.** The order was strata < lmk-27b < lmk-fn. I was wrong about lmk-fn: bench's 675 tok/s is a ~4k prompt
   made of one sentence repeated, whose n-gram table rows are few and come from memory after the first pass; this
   step read 10k tokens of real code at 155 tok/s, and the rate rose through the session (to ~310) as rows came into
   memory. The model page already says first reads are slow (NGT-003); its numbers are for Qwen4, whose table fits in
   the file cache. During phase b only 6.3 of the table's 29.8 GiB was in memory (mincore, `residency.py` of NGT exp02)
   with about 170 MB of memory free.
3. Held: strata 36 s against 96 s and 89 s.
4. Half held. strata did read the whole 40k again (53 s). lmk restored the history in 0.5–2.6 s, but the step still
   took 22–29 s, because a step after a restart brings a new file (~5k tokens) that has to be read, and lmk reads it
   3–4× slower than strata. "Starts in a few seconds" was true only of the restore, not of the step.
5. Held: 123 s against 316 s and 271 s (with the capped steps above).
