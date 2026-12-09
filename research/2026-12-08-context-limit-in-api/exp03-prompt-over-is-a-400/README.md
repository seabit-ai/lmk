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
(not run yet)
