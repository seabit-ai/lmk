# How a client learns the context limit, and what happens past it

2026-12-08. Owner: "How does customer know the ctx limit? Do we return them in api?"

## Findings

### CTX-001 The standard endpoint does not say; lmk's own endpoint and two things for people do
`GET /v1/models` returns `id`, `object`, `owned_by` (`lmk/server.py`). The limit in use — the engine's fit at load,
after any lowering for memory — is in `GET /lmk/v1/status` (`model.context_length`), in `lmk status`, and in the
client snippet `lmk up` prints (`contextWindow: …`), which is a copy made at that moment.

### CTX-002 `model.context_length` in the config does not limit anything
exp01: with `context_length: 4096` the server ran at 262,144 and answered a 7,671-token prompt. The engine fits the
context to memory starting from the model's own maximum; the configured number only raises its disk-budget target
(`cache_store.ensure_max_kv_size`). The README documents the key as the context ("default: the model's maximum;
lmk lowers it if memory is short"). Whether an earlier engine honoured it: not checked.

### CTX-003 A prompt longer than the context: HTTP 500 when not streaming, a silent empty reply when streaming
exp02, context fitted at 4,352, prompt 5,836 tokens. Not streaming: 500 `internal_error` carrying the engine's
sentence ("Prepared prompt has 5,836 tokens, exceeding the fitted 4,352-token context"). Streaming — what agents
use: HTTP 200, no content, no finish reason, no error; the connection ends. lmk counts the prompt's tokens before
it sends anything (`prepare_chat`'s preflight), so it has what it needs to refuse first.

### CTX-004 An answer is not stopped at the context
exp02: 3,790 prompt tokens + 1,000 written = 4,790 against a fit of 4,352; ended at `max_tokens`.

### CTX-005 Open: a 64 GB Mac showing 1M for Qwen4 where lmk's list says 430k
Owner, 2026-12-08. The number shown is the engine's fit at load (working set and memory in use, read at that
moment); the list's 430k is the same formula with numbers assumed for 64 GB, never measured there. Waiting for
that Mac's `Model context auto-fit` log line. Not explained.

## Experiments
- [exp02-prompt-longer-than-the-fitted-context](exp02-prompt-longer-than-the-fitted-context/README.md) — 500 not streaming, an empty 200 streaming; an answer runs past the context.
- [exp01-prompt-longer-than-the-context](exp01-prompt-longer-than-the-context/README.md) — the configured 4,096 was not the limit; nothing tested past a limit.

## Decision log
- 2026-12-08, owner: "agree" to looking into it — which field agents read from `/v1/models`, and what lmk does
  today with a prompt longer than the context — before deciding anything.
