# exp06 — exp05 again: the answer stops at the context

## 目的
lmk now gives each request at most (context − prompt) tokens to write. Does the real server stop the answer
there, and say `length`?

## 对比基准
exp05 (same harness, lmk without the cap): `answer-over` wrote 1,000 tokens, total 4,790 against a context of 4,096.

## 方法
exp05's `run.sh` and `probe.py` unchanged: `qwen3.8-27b-4bit`, `thinking: false`, KV 16-bit,
`context_length: 4096`, one request at a time, M3 Ultra 96 GB.

## 预期（跑之前写）
1. `answer-over` (prompt 3,790, `max_tokens` 1,000): 200, **306** tokens written, `finish_reason: length`, total
   4,096, streaming and not (90%). The remaining doubt: whether the engine counts `max_tokens` exactly.
2. `fits` (1,887, `max_tokens` 50) answers as before with `stop`; `prompt-over` is the 400 (95%).

## 运行
`./run.sh`

## 结果
Run 2026-12-08, lmk dc506d7, engine 8f1aeee. Context in use 4,096.

| case | prompt tokens | not streaming | streaming |
|---|---|---|---|
| `fits` | 1,887 | 200, `MAGPIE-2000`, `stop` | the same |
| `prompt-over` | 5,836 | HTTP 400 `context_length_exceeded` | the same |
| `answer-over` | 3,790 + `max_tokens` 1,000 | 200, **306** tokens written, `finish_reason: length`; total **4,096** | the same |

Both expectations held; the engine counts `max_tokens` exactly.

Not measured: a thinking model whose thinking alone uses up the room (the client then gets `length` with no
answer text, as with a small `max_tokens`); a tool call cut off by the cap.
