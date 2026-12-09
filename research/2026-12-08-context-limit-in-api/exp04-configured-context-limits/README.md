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
(not run yet)
