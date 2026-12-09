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
Run 2026-12-08, lmk 90bf9b7, engine 8f1aeee. The engine fitted **4,352 tokens** (`working_set=18.50GiB
baseline=14.95GiB`); lmk logged `LmkContextLowered` (requested 262,144, in use 4,352).

| case | prompt tokens | not streaming | streaming |
|---|---|---|---|
| `fits` | 1,887 | 200, `MAGPIE-2000` | 200, `MAGPIE-2000` |
| `prompt-over` | 5,836 | **HTTP 500**, `{"error": {"type": "internal_error", "message": "lmk failed on this request: Prepared prompt has 5,836 tokens, exceeding the fitted 4,352-token context"}}` | **HTTP 200 and an empty stream**: no content, no finish reason, no usage, no error chunk — the connection just ends |
| `answer-over` | 3,790 + `max_tokens` 1,000 | 200, 1,000 tokens written, `finish_reason: length` (at `max_tokens`); total 4,790 | the same |

Against the expectations:
1. Context in use between 4,096 and 8,192: yes, 4,352.
2. `prompt-over` is an error, not an answer: yes. "The wording does not tell the client": **half wrong** — not
   streaming, the engine's sentence comes through and names both numbers; but it is a 500 `internal_error` (the
   server's fault, by its own account) and nothing a client can match on. Streaming is worse than I expected: I
   wrote "an HTTP 200 that ends with an error chunk"; there is no chunk at all. `server._route_post` sends the
   error body only if no response byte has gone out, and a stream has already started when the engine refuses.
3. `answer-over`: generation ran past the fitted context (4,790 tokens against 4,352) and ended at `max_tokens`.
   Nothing stops an answer at the context.
4. The server stayed up; the next requests answered.

Not measured: what the memory does when an answer runs far past the fit (here 438 tokens past); a prompt with
images; the same on a Mac where the fit is small for real.
