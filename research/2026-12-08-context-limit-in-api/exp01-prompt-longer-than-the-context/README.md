# exp01 — a prompt longer than the context, and an answer that runs past it: what does the client get?

## 目的
I found no code in lmk that refuses a prompt for being longer than the context (admission only caps its memory
share at the context). What does a client actually get: an error (which?), a cut prompt, or an answer?

## 方法
A temporary lmk on port 1299 (stopped by PID), `qwen3.8-27b-4bit`, `thinking: false`, `context_length: 4096`, KV
16-bit, one request at a time, M3 Ultra 96 GB. `probe.py` sends, streaming and not streaming, temperature 0:
- `fits`: about 2k prompt tokens, `max_tokens` 50 — the control.
- `prompt-over`: about 6k prompt tokens; the first line carries a code word the answer must repeat.
- `answer-over`: about 3.9k prompt tokens and `max_tokens` 1000 — the answer would cross 4,096.
Kept: HTTP status, the error body or the finish reason and usage, whether the code word comes back, the server log.

## 预期（跑之前写）
1. `prompt-over` is not refused with a clear message (75%): I expect either an answer as if nothing were wrong —
   the engine treats the context as a memory plan, not a wall (45%) — or HTTP 500 "request failed inside lmk" from
   an engine exception (30%). A 400 naming the limit: 25%.
2. If it answers, the code word from the first line is repeated (70%): nothing cuts the prompt.
3. `answer-over`: generation runs past 4,096 and stops for another reason (`stop`, or `length` at `max_tokens`)
   (60%); stops at the context with finish reason `length` (30%); error (10%).
4. Streaming and non-streaming behave the same (80%).

## 运行
`./run.sh`

## 结果
Run 2026-12-08, lmk a1977c4, engine 8f1aeee. **The experiment did not test what it set out to: the 4,096 was never
the limit.** `lmk status` on the temporary server: context in use 262,144, requested 4,096. The engine's log:
`VLM prompt cache context target: configured=4,096 fitted=262,144 effective=262,144`.

So all six requests ran against a 262k context and all answered (HTTP 200, code word repeated; `answer-over`
stopped at `max_tokens` with `length`). The prompts were also a third longer than I aimed for (2,496 / 7,671 /
4,984 tokens: the sentences are about 17 tokens, not 13). Expectations 1–4 are untested, not confirmed.

What it did show (CTX-002): `model.context_length` in the config does not limit anything on this engine. The
engine fits the context to memory from the model's own maximum (`batched_vision/model_kit.py`: the effective
context is the fit's result) and uses the configured number only as a floor for its disk budget
(`cache_store.ensure_max_kv_size`: "keep the larger configured or fitted context"). Whether an earlier engine
honoured it was not checked.

Next: exp02 makes the engine's own fit small.
