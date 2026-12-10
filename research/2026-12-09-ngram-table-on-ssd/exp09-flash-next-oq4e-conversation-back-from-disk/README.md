# exp09 — Flash-Next oQ4e: a conversation coming back from disk after a restart

## Purpose
exp08's `lmk bench` printed "cached prefill 4033k tok/s". The server log says that request continued from
memory (`restoreSource: hot`, `restoreMs: 1`), so the figure is a clamp, not a disk speed. The model list
wants the speed of the cached part coming back from disk.

## Method
A temporary lmk by name on port 1236 (thinking off, table on SSD by itself), one fixed prompt of about 4k
tokens and one of about 30k (`probe.py`: numbered sentences, temperature 0, 8 tokens out). Stop that lmk by
PID, start it again on the same cache directory, send both prompts again. Read `restoreMs`,
`restoreSource`, `cachedTokens`, `ttftMs` of each from the server log. M3 Ultra 96 GB, resident lmk stopped.

## Expectations (written before the run)
1. After the restart both prompts come back from disk (`restoreSource: disk`), all but the last partial
   block. 85%.
2. Restore speed 30k–120k tok/s (the listed models: 21k–175k). 60%.
3. First token after the restart: under 0.5 s at 4k, under 2 s at 30k. 60%.

## Run
`./run.sh`
