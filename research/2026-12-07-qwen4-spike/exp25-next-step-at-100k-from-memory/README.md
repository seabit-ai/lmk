# exp25 — the next step after a 100k-token prompt, when the engine can serve it from memory

## 目的
The model page says "Past 100k tokens the next step is no longer instant: 1.5 s at 107k, 7.4 s at 324k". exp24:
those runs (exp13, thinking on, a probe that returns only the answer) took the disk fallback. What is the next
step with the recommended `thinking: false`, and with thinking on when the client returns the thinking?

## 对比基准
exp13 at 100k: step 2 first token 1.5 s (`restoreMs` 969, from disk).

## 方法
exp13's probe and setup (temporary lmk on 1299, one request at a time, KV 16-bit, cache limit 200 GB, M3 Ultra
96 GB) at 100k tokens, three steps. Arms: `off` (`thinking: false`, probe returns the answer only — as exp13),
`high-content-only` (exp13 again, same day), `high-with-reasoning` (the probe returns `reasoning_content` too).
`restoreSource`, `restoreMs`, `ttftMs` from `LmkChatDone`.

## 预期（跑之前写）
1. `off`: steps 2 and 3 from memory, `restoreMs` under 50 ms, first token under 0.7 s (75%).
2. `high-content-only`: from disk, about 1 s restore, as exp13 (80%).
3. `high-with-reasoning`: from memory like `off` (70%).

## 运行
`./run.sh`

## 结果
(not run yet)
