# exp14 — where the 7 s go on the step after a 324k-token prompt

## 目的
exp13: the follow-up to a 324k-token prompt took 7.4 s to its first token. The server's own line for that request
says `restoreMs` 6,472 of `ttftMs` 7,150: the time is bringing the saved state back from disk, not reading the 215
new tokens. Per restored token that is twice the two smaller sizes:

| restored tokens | restoreMs | tokens/s |
|---|---|---|
| 31,232 | 266 | 117k |
| 107,008 | 969 | 110k |
| 323,840 | 6,472 | 50k |

One condition differed at 324k: the cache directory (limit 60 GB) filled during that conversation and lmk evicted
4.3 GB of it. Is the slower rate the full cache directory, or the size itself?

## 方法
exp13's arm at 300k only, the cache limit raised to 200 GB so nothing is evicted, and a third step added (one more
short follow-up) so the same state is restored twice. Everything else as exp13 (lmk branch `qwen4-wiring`, engine
19005d2, KV 16-bit, effort high, greedy, one request, M3 Ultra 96 GB, resident 27B idle). Read `restoreMs`,
`ttftMs`, `cacheEvictedMib` from the server's `LmkChatDone` lines.

## 预期（跑之前写）
- No eviction this time (95%).
- Step 2 restore: I do not know which way this goes. 45% it drops to about 3 s (≈110k tok/s, the eviction was the
  cost); 55% it stays near 6.5 s (the rate falls with size for a reason I have not found).
- Step 3 restores about as fast as step 2, within 20% (70%).

## 结果
One run, 2026-12-07, lmk 4bc7b20, engine 19005d2. `raw/done-lines.jsonl`, `raw/probe.jsonl`.

| step | restored tokens | restoreMs | first token (server) | evicted |
|---|---|---|---|---|
| 1 (the 324k read) | 0 | — | 310.5 s | 0 |
| 2 | 323,840 | 6,156 | 6.7 s | 0 |
| 3 | 323,840 | 3,383 | 4.3 s | 0 |

Nothing was evicted (the cache held 45–46 GB of a 200 GB limit) and step 2 still took 6.2 s to restore: **the full
cache directory in exp13 was not the cause.** The same state restored a second time, one step later, took 3.4 s —
96k tok/s, the rate the two smaller sizes showed in exp13. So the first restore after a very long read is about
twice as slow as the next one. Both answers right.

Against the expectations: no eviction, as expected; step 2 stayed near 6.5 s (the side I gave 55%); step 3 was not
within 20% of step 2 — it was 45% faster, which I had not considered.

Not established: why the first restore is slower. Two readings I have not tested — the 324k tokens of state are
still being written or flushed when step 2 asks for them; or the first read pulls the files from disk and the
second finds them in the OS file cache. A pause between step 1 and step 2 would separate the first from the rest.
Not run.
