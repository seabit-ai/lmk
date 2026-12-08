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
2026-12-08, engine 19005d2, one run per arm; `raw/done-lines-<arm>.jsonl`, `raw/probe-<arm>.jsonl`. Prompt 107,2xx
tokens, first read 87.8–88.0 s in every arm.

| arm | step 2: source · restoreMs · first token (client) | step 3 |
|---|---|---|
| `off` | memory · 26 · 0.23 s | memory · 24 · 0.24 s |
| `high-content-only` | disk · 930 · 1.37 s | disk · 956 · 1.51 s |
| `high-with-reasoning` | memory · 27 · 0.31 s | memory · 23 · 0.24 s |

**With the recommended `thinking: false` the next step after a 107k-token prompt starts in 0.23 s, from memory.**
The 1.5 s of exp13 is the disk fallback and belongs to "thinking on, the client returns the answer only".
All nine answers are right (the probe marks one wrong: it wants `cork sheets`, the model wrote `Cork sheets`).

Against the expectations: all three as expected.

Not measured: the memory path at 324k; what the held state costs in memory and whether lmk's memory guard counts it.
