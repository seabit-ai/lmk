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
