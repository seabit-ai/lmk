# exp02 — a prompt longer than the context the engine fitted, and an answer that runs past it

## 目的
exp01's question, with a limit that is real: the engine's own fit (exp01: the configured number is not one).

## 对比基准
exp01 (same requests against a 262k context: all answered).

## 方法
`serve_small_fit.py` runs `lmk serve` with one number changed: the GPU working set the engine's context fit reads
(18.5 GiB instead of this Mac's 77.76), so that the fit leaves room for only a few thousand tokens. Everything
else as exp01: `qwen3.8-27b-4bit`, `thinking: false`, KV 16-bit, one request at a time, M3 Ultra 96 GB, the same
three shapes (`fits` about 2k tokens, `prompt-over` about 6k, `answer-over` about 3.9k + `max_tokens` 1000),
not streaming and streaming. `raw/run.log` records the context lmk reports in use; the cases are judged
against that number, whatever it turns out to be.

## 预期（跑之前写）
Having read the engine since exp01: a prompt longer than the fit makes `make_request_prefill_plan` raise, and the
engine hands that error to the one request.
1. The context in use is between 4,096 and 8,192 (70%); if it is above the `prompt-over` prompt the run says
   nothing and needs a smaller working set.
2. `prompt-over` (if over): an error, not an answer (75%). Its wording does not tell a client that the prompt is
   too long or what the limit is (65%) — I expect lmk's generic "request failed inside lmk" with HTTP 500, or for
   a stream an HTTP 200 that ends with an error chunk.
3. `answer-over`: I do not know. Generation runs past the fitted context and ends at `max_tokens` (50%); ends
   early with `length` at the context (30%); error (20%).
4. The server stays up and `fits` still answers after the failures (90%).

## 运行
`./run.sh`

## 结果
(not run yet)
