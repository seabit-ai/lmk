# An agent session as the user feels it: strata vs lmk (ASV)

2026-12-11. Question (owner): strata decodes Flash-Next about 2× faster than lmk on the same Mac (SOM-001, DSG-001).
Is there any reason for a 96 GB user to choose lmk? It is decided by what the user of an agent feels: seconds per
step, tool calls that come back right, and the first step after a restart. Three options are on the table:
1. lmk stops listing Flash-Next and points to strata.
2. lmk drives strata as Flash-Next's engine.
3. lmk is given up.

## Findings
### ASV-001 — strata reads prompts 2–4× faster than lmk in an agent session (exp01)
M3 Ultra 96 GB, one request at a time, a 10-step code-review session with tools. strata read new tokens at
645–753 tok/s on every step. lmk with Flash-Next (table on SSD) read 155 tok/s on the first step and rose to ~310
as the table's rows came into memory; lmk with the 27B read 233–320. Waiting for the first piece over steps 1–8:
strata 36 s, lmk-fn 96 s, lmk-27b 89 s.

### ASV-002 — lmk's restart edge is smaller than the restore suggests (exp01)
After a restart lmk restored ~33.5k tokens of history in 0.5–2.6 s, strata (setup defaults) read all 40k again in
53 s. But the step also brings ~5k new tokens, so lmk's step took 22–29 s against strata's 53 s. Not measured:
strata with `--conversation-spill-persist`, which keeps its SSD cache tier across restarts (exp02).

### ASV-003 — all three arms got the agent tasks right (exp01)
15/15 each. The quality question does not separate them at this size.

### ASV-004 — in the long session every arm sometimes used the whole 1,500-token step on thinking or text (exp01)
lmk-fn 3 steps, lmk-27b 2, strata 1. The thinking text was not kept; the cause is not known.

### ASV-005 — `--conversation-spill-persist` does not help a single agent session across a restart (exp02)
With the flag on, nothing was on the SSD at the stop (one empty file) and step 9 read all 39,574 tokens again in
52.4 s, as without it (53.1 s). The SSD tier holds conversations the RAM tier evicts; one session is never evicted.
So for this shape lmk's restart edge stands: 22–29 s against 52 s (ASV-002). Not measured: sessions with evictions.

### ASV-006 — on Qwen4 35B-A3B lmk is the faster one in an agent session (exp03)
Thinking off on both, same session as exp01. strata (its Ultra build) read prompts at ~420 tok/s on every step;
lmk at 670–1,320. Waits: step 0 7.4 s against 23.3 s, steps 1–8 23.8 s against 55.5 s, after a restart 5.6 s
against 90.2 s. strata decodes faster (~100 against lmk's 45–70 tok/s) and its build wrote more per step. Tasks
15/15 each. By the rule of docs/design/2026-12-11-lmk-after-strata.md lmk wins three of four items.

## Decision log
- 2026-12-11: owner "y, go" for exp01 (three arms: strata Flash-Next, lmk Flash-Next, lmk 27B).
