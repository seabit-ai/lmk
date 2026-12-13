# exp02 — strata with `--conversation-spill-persist`: the first step after a restart

## Purpose
In exp01 strata, run with its setup defaults, read the whole 40k-token history again after a restart (53 s to the
first piece), while lmk restored it from disk (ASV-002). strata has an opt-in flag, `--conversation-spill-persist`,
that keeps the SSD tier of its conversation cache across engine restarts. With it on, is lmk's restart edge gone?

## Method
exp01's strata arm, unchanged (same machine, config `strata-iq3_s.json` + `reasoning_effort: low`, same `tasks.py`
and `session.py`, same session text from lmk main 19b20a7) except one engine argument added:
`--conversation-spill-persist`. The server is stopped with SIGTERM, which strata's server turns into QUIT to the
engine. After each stop the spill folder (`~/src/Strata-data/conversation-spill`) is listed; after each start the
engine log's "conversation cache" lines are kept (they say how many conversations were adopted from the SSD).

What strata's documentation says (DETAILS.md): the SSD tier holds "parked conversations the RAM tier evicts or
cannot hold"; with the flag, "a resumed session reads its tokens back from the SSD instead of prefilling them". I did
not find code in the Qwen engine (`engine/src/program/generate.cpp`) that writes the conversations still in RAM to the
SSD at QUIT; the Hy4 engine's header says it does that, and that is another model family.

## Expectations (written before the run)
1. **Step 9 is still a full read (cached_tokens near 0, 45–60 s).** 60%. Reasoning: a session with one conversation
   never has it evicted from the RAM tier, so nothing reaches the SSD, unless a write at QUIT exists that I missed.
2. If something is written (the folder is not empty after the stop at the end of phase a), step 9 reads back most
   of the 40k and its first piece comes in under 15 s. 80%, given that condition.
3. Tasks 15/15 and steps 0–8 within 15% of exp01's times. 80%. The flag should change nothing before a restart.

## Baseline
exp01, strata arm: step 9 53.1 s (40,145 tokens, 0 cached); step 10 8.7 s.

## Run
`./run.sh`

## Result (2026-12-11, lmk 1f8575d, strata 7db50583b)

| step | prompt tokens | cached | first piece | to the end |
|---|---|---|---|---|
| 0 | 10,064 | 0 | 13.4 s | 14.1 s |
| 1–8 | | | 35.3 s summed | 114.7 s summed |
| 9, after restart | 39,574 | **0** | **52.4 s** | 72.7 s (length) |
| 10 | 45,208 | 39,569 | 7.9 s | 23.0 s |

The spill folder after each stop: one file, 0 bytes. The engine log at the restart: "kept across restarts: 0
conversations adopted from the last run, 0 MiB". Tasks 15/15. One run.

Against the expectations:
1. Held: step 9 read everything again, 52.4 s (exp01: 53.1 s). Nothing was written to the SSD tier.
2. Not tested: its condition (something written) did not happen.
3. Held: tasks 15/15; step 0 13.4 s as in exp01, steps 1–8 35.3 s against 36.0 s.

Not measured: a session in which the RAM tier evicts a conversation (more than four parked, or more than 8 GiB),
which is what the SSD tier is for; whether a later strata writes resident conversations at QUIT.
