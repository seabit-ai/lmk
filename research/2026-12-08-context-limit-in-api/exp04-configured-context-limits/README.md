# exp04 — exp01 again: does a configured `model.context_length: 4096` limit now?

## 目的
exp01 found that the configured 4,096 limited nothing (the engine ran at 262,144). lmk now takes the smaller of
the configured value and the engine's fit as the context in use. Does the real server behave so?

## 对比基准
exp01 (same harness: context in use 262,144; every request answered). exp03 for the shape of the refusal.

## 方法
exp01's `run.sh` and `probe.py` unchanged: `qwen3.8-27b-4bit`, `thinking: false`, KV 16-bit,
`context_length: 4096`, one request at a time, M3 Ultra 96 GB; `fits` about 2k tokens, `prompt-over` about 6k,
`answer-over` about 3.9k + `max_tokens` 1000; not streaming and streaming.

## 预期（跑之前写）
1. `lmk status` reports context in use 4,096, requested 4,096 (95%).
2. `prompt-over` (5,836 tokens in exp02): HTTP 400 `context_length_exceeded` naming 4096 and the prompt's count,
   both ways (95%).
3. `fits` answers (95%). `answer-over` (3,790 + 1,000): answers and runs past 4,096 to `max_tokens` (90%) — the
   limit is on the prompt only.
4. No `LmkContextLowered` line in the log: nothing was lowered for lack of memory (85%).

## 运行
`./run.sh`

## 结果
Run 2026-12-08, lmk 9c37f14, engine 8f1aeee. Context in use **4,096**, requested 4,096.

| case | prompt tokens | not streaming | streaming |
|---|---|---|---|
| `fits` | 2,496 | 200, `MAGPIE-2000` | 200, `MAGPIE-2000` |
| `prompt-over` | 7,671 | HTTP 400 `context_length_exceeded`, "…4096 tokens on this Mac… 7671 tokens" | the same |
| `answer-over` | 4,984 | HTTP 400 `context_length_exceeded` (4096 / 4984) | the same |

Against the expectations: 1, 2 and 4 held (no `LmkContextLowered` line). **3 was not tested, and that is my
mistake**: I quoted exp02's token counts, but this is exp01's `probe.py`, whose sentences-per-token estimate makes
every prompt about 30% longer — so `answer-over` was itself a prompt over the limit (4,984) and was refused, as it
should be. Whether an answer runs past a *configured* context: exp05, with exp02's probe.
