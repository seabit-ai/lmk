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

## Result (2026-12-10 03:18–03:21, lmk 7b2e41f plus the uncommitted model-list entry, engine d0fd05d)

The prompts came to 3,450 and 26,657 tokens; the long one begins with the short one, so in the first life
its first 3,328 tokens already came from disk.

| life | prompt | from cache | restore | first token |
|---|---|---|---|---|
| first | 3,450 | 0 | | 10.1 s |
| first | 26,657 | 3,328 (disk) | 63 ms — 53k tok/s | 37.8 s (23,329 new tokens: about 620 tok/s) |
| after the restart | 3,450 | 3,328 (disk) | 2,703 ms | 3.2 s |
| after the restart | 26,657 | 26,624 (disk) | 2,547 ms — 10.5k tok/s | 2.8 s |

Against the expectations:
1. Held.
2. Held inside one life (53k tok/s); **failed** on the slow side after the restart: 2.5–2.7 s whether 3k or
   27k tokens come back.
3. **Failed**: 3.2 s and 2.8 s, not under 0.5 s and 2 s.

After a restart a conversation on this model comes back in about 3 seconds, the same at 3k and 27k tokens.
I did not look into what the 2.5 s is. The very first request after loading also read slowly (3,450 tokens
in 10.1 s, against 6.0 s for 4,034 in exp08's bench after a warm-up request).

For the model list: 53k tok/s is the figure comparable with the other rows (theirs are `lmk bench`'s restore
inside one life); the page gives the 3 seconds.

Found on the way, not fixed: `lmk bench` prints "now it comes back from disk" and a cached-prefill speed
when the server continued from memory (`restoreSource: hot`); on this model that printed 4033k tok/s.
