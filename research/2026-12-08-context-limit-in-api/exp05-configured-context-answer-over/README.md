# exp05 — exp04 with prompts of the intended size: an answer that runs past a configured context

## 目的
exp04's `answer-over` prompt was longer than the limit, so the question stayed open: with
`model.context_length: 4096`, does a prompt that fits get an answer that runs past 4,096?

## 对比基准
exp04 (same server setup); exp03 (same probe, limit from the engine's fit: the answer ran to 4,790 tokens).

## 方法
exp04's `run.sh`; `probe.py` is exp02's (17 tokens a sentence: `fits` 1,887, `prompt-over` 5,836, `answer-over`
3,790 + `max_tokens` 1,000). `qwen3.8-27b-4bit`, `thinking: false`, KV 16-bit, M3 Ultra 96 GB.

## 预期（跑之前写）
1. `fits` answers; `prompt-over` is the 400 (95%).
2. `answer-over`: 200, 1,000 tokens written, `finish_reason: length`, total 4,790 — past the configured 4,096
   (90%). Nothing in lmk or the engine stops an answer at the context.

## 运行
`./run.sh`

## 结果
(not run yet)
