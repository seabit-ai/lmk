# exp23 — is the slow first restore at 324k a restore waiting for the save of the same state?

## 目的
exp14: the step right after a 324k-token read took 6.2 s to bring the state back from disk, the next step 3.4 s;
a full cache directory was ruled out. Read from the engine since (`cache_io_thread.py`): one thread does all
cache I/O; a restore job has priority over a save job in the queue, but a save that has started runs to its end.
lmk's `restoreMs` counts from the call into the engine to the first progress report, so it includes any wait
in that queue. Step 2 was sent about 3 s after step 1 returned. Is the extra 3 s the tail of step 1's save?

## 对比基准
exp14 (same model, engine 19005d2, same prompt builder): step 2 6,156 ms, step 3 3,383 ms.

## 方法
exp14's setup (temporary lmk on 1299, `model.path` lmstudio 4-bit, KV 16-bit, cache limit 200 GB, one request at
a time, default effort, M3 Ultra 96 GB, resident 27B idle) and its probe at 300k, with a pause in two places and a
fourth step: read → [pause A] → step 2 → step 3 → [pause B] → step 4. Arms: `nopause` (A = 0, B = 90 s) and
`pause90` (A = 90 s, B = 90 s). While it runs, `run.sh` writes the cache directory's size every 2 s with a
timestamp (`raw/cache-size-<arm>.txt`), to see how long the directory keeps growing after step 1 has returned.
`restoreMs` from the server's `LmkChatDone` lines.

## 预期（跑之前写）
1. `nopause` repeats exp14: step 2 restore 5.5–7 s, step 3 3–4 s (80%).
2. `pause90`: step 2 restore 3–4 s — the wait is gone (70%). If it stays near 6 s the queue is not the cause and
   I have no second candidate ready except the OS file cache, which a pause would not change.
3. The cache directory is still growing when step 1 returns, and stops within 10 s (60%); in `nopause` the end of
   the growth falls inside step 2's restore (60%).
4. Step 4 (after 90 s idle) restores in 3–4 s in both arms (75%): being idle does not make a restore slow.

## 运行
`./run.sh nopause pause90`

## 结果
(not run yet)
