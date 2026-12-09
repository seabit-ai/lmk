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

### CTX-006 No field on `/v1/models` is standard; `max_model_len` has the most readers, and most clients read nothing
Web research by a subagent, 2026-12-08, from docs and source it fetched (seven client repos cloned that day); I
checked five of its quotes against those clones (OpenClaw's field list, OpenCode's vLLM reader, Cline's and
Codex's error code, OpenCode's and OpenClaw's overflow patterns) and they are as quoted. The rest is as reported.
- **Servers.** vLLM: `data[].max_model_len` (the serving limit); oMLX copies that name. llama.cpp:
  `data[].meta.n_ctx_train` (the model's maximum) and `meta.n_ctx` (in use), plus `/props`. LM Studio and Ollama
  put nothing on `/v1/models`; theirs is on their own endpoints. OpenRouter: `data[].context_length`.
- **Clients pointed at a custom OpenAI-compatible URL.** OpenClaw is the only one found that reads the listing
  generically: its config's `contextWindow`, else `meta.n_ctx_train`, else top-level `context_length` /
  `context_window` / `context_size` / `max_model_len`, else 128,000. OpenCode and Continue read `max_model_len`
  only under their `vllm` provider (OpenCode also wants `owned_by == "vllm"`). Cline, Roo Code, Aider, Codex, Zed,
  and the generic providers of Continue and OpenCode do not ask the server: a setting, or a built-in default
  (Roo 128,000; Codex 272,000; Continue 32,768).

### CTX-007 The one overflow signal every detecting client matches is `context_length_exceeded`
Same research. Codex matches `error.code == "context_length_exceeded"` (HTTP 400) and compacts; Cline matches that
code plus message patterns and retries once; OpenCode matches the code and about 35 patterns and compacts;
OpenClaw and Continue match patterns that include `context_length_exceeded`. llama.cpp answers 400
`exceed_context_size_error`, vLLM 400 with "maximum context length is N tokens", Ollama cuts the history without
an error by default. lmk's 500 with "exceeding the fitted 4,352-token context" (CTX-003) matches none of the
codes; whether any client's pattern list happens to match its wording was not checked.
Not verified by anyone here: OpenAI's own documentation of the code (the evidence is Codex's source), LM Studio's
error.

## Experiments
- [exp06-answer-stops-at-the-context](exp06-answer-stops-at-the-context/README.md) — with the cap: 306 tokens, `length`, total exactly 4,096.
- [exp05-configured-context-answer-over](exp05-configured-context-answer-over/README.md) — configured 4,096: an answer still runs past it (4,790).
- [exp04-configured-context-limits](exp04-configured-context-limits/README.md) — configured 4,096 is now the context in use; prompts over it are the 400.
- [exp03-prompt-over-is-a-400](exp03-prompt-over-is-a-400/README.md) — with the refusal in lmk: HTTP 400 `context_length_exceeded`, streaming and not.
- [exp02-prompt-longer-than-the-fitted-context](exp02-prompt-longer-than-the-fitted-context/README.md) — 500 not streaming, an empty 200 streaming; an answer runs past the context.
- [exp01-prompt-longer-than-the-context](exp01-prompt-longer-than-the-context/README.md) — the configured 4,096 was not the limit; nothing tested past a limit.

## Decision log
- 2026-12-08, owner: "agree" to looking into it — which field agents read from `/v1/models`, and what lmk does
  today with a prompt longer than the context — before deciding anything.
- 2026-12-08, owner: "Yes, let's fix them" to refusing an over-long prompt before any byte is sent (HTTP 400,
  `context_length_exceeded`). Ruling and rejected options: `docs/design/2026-12-08-context-limit.md`.
- 2026-12-08, owner: "agree, add both" (`context_length` and `max_model_len` on `/v1/models`); "agree" to making
  `model.context_length` a real limit (the smaller of it and what fits).
- 2026-12-08, owner: "agree" to stopping an answer at the context (`finish_reason: length`).
