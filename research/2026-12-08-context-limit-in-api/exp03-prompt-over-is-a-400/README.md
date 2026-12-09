# exp03 — exp02 again, with lmk refusing an over-long prompt before any byte is sent

## 目的
Does the refusal added to `server._route_post` (HTTP 400, `error.code: "context_length_exceeded"`) reach a client
on the real engine, streaming and not, and does everything else stay as it was?

## 对比基准
exp02 (same harness, same three shapes, lmk without the check): `prompt-over` was HTTP 500 not streaming and an
empty HTTP 200 streaming.

## 方法
exp02's `run.sh`, `probe.py` and `serve_small_fit.py` unchanged (working set read as 18.5 GiB so the engine fits a
few thousand tokens); `qwen3.8-27b-4bit`, `thinking: false`, KV 16-bit, one request at a time, M3 Ultra 96 GB.
The one thing that differs is the lmk code under test.

## 预期（跑之前写）
1. The fit is 4,352 again (85%; it depends on the baseline memory the engine reads at load).
2. `prompt-over`: HTTP 400 with `code: context_length_exceeded` and both numbers (5,836 and the fit), not
   streaming **and** streaming (90%). lmk counts the prompt with the engine's own tokenizer, so the two counts
   should agree; if lmk's count were lower than the engine's, the old 500 / empty 200 would show instead.
3. `fits` and `answer-over` as in exp02: answered; `answer-over` still runs past the fit to `max_tokens` (95%) —
   this change does not touch it.
4. The server stays up (95%).

## 运行
`./run.sh`

## 结果
Run 2026-12-08, lmk e5bf7e1, engine 8f1aeee. The engine fitted **4,352 tokens** again.

| case | prompt tokens | not streaming | streaming |
|---|---|---|---|
| `fits` | 1,887 | 200, `MAGPIE-2000` | 200, `MAGPIE-2000` |
| `prompt-over` | 5,836 | **HTTP 400**, `code: context_length_exceeded`, "This model's maximum context length is 4352 tokens on this Mac. However, your messages resulted in 5836 tokens. Please reduce the length of the messages." | **the same HTTP 400** |
| `answer-over` | 3,790 + `max_tokens` 1,000 | 200, 1,000 tokens, `finish_reason: length`; total 4,790 | the same |

All four expectations held. lmk's count and the engine's agree (5,836 in both exp02's engine error and this
refusal). `raw/serve.log` has one `LmkPromptTooLong` line per refusal with `promptTokens` and `contextLength`.

Not measured: a prompt with images (lmk's count before admission covers the text only, so an over-long prompt
with images can still reach the engine and fail the old way); a real agent client reacting to the 400.
