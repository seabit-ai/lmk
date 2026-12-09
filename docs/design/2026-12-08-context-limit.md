# The context limit: what a client is told

Date: 2026-12-08. Evidence: `research/2026-12-08-context-limit-in-api/notes.md` (CTX-001..007, exp01..03).
Started from the owner's question: "How does customer know the ctx limit? Do we return them in api?"

## The facts this starts from
- No standard field carries the context on `/v1/models`, and most agents do not ask the server: the user types
  the number in, or the agent uses a built-in default (CTX-006).
- One signal is shared by every agent that reacts to an over-long prompt: HTTP 400 with
  `error.code: "context_length_exceeded"` (CTX-007).
- lmk answered an over-long prompt with HTTP 500 `internal_error` not streaming and with an empty HTTP 200
  streaming (CTX-003, exp02).
- `model.context_length` in the config limits nothing on this engine (CTX-002); an answer is not stopped at the
  context (CTX-004).

## Point 1 — an over-long prompt is refused before any byte is sent. DECIDED (owner: "Yes, let's fix them")
HTTP 400, `error.code: "context_length_exceeded"`, `param: "messages"`, the same streaming and not. The message
is OpenAI's sentence with one addition ("on this Mac"): "This model's maximum context length is N tokens on this
Mac. However, your messages resulted in M tokens. Please reduce the length of the messages." — agents that match
wording instead of the code look for "maximum context length is N tokens".
The check is lmk's own (`server._route_post`), on the token count it already makes before admission, against the
context the engine is running with; the comparison is the engine's (`>`; a prompt that exactly fills the context
is let in). Logged as `LmkPromptTooLong` with both numbers. Built and measured: exp03.

Why this first: whatever an agent believes the context to be, this is the moment it finds out, and it is the one
thing that works for agents that never read `/v1/models`.

Known gap: a prompt with images. lmk's count before admission covers the text only, so such a prompt can pass
this check, be refused by the engine, and fail the old way.

Rejected:
- **Only add a context field to `/v1/models`.** Reaches one client we know of (OpenClaw) in general, two more
  under a `vllm` provider setting; does nothing for the rest.
- **Truncate the conversation silently** (Ollama's default). The agent loses part of its history without being
  told, and its own compaction never runs.
- **Change the engine to raise a typed error.** The count is already in lmk before any byte goes out; no engine
  change is needed.

## Point 2 — `/v1/models` carries the context under two names. DECIDED (owner: "agree, add both")
`context_length` and `max_model_len`, both the context **in use on this Mac** (the number `lmk status` shows),
not the model's maximum. `max_model_len` is what OpenCode and Continue read under their `vllm` provider and what
vLLM and oMLX send; `context_length` is the plainest name and one of those OpenClaw looks for (CTX-006).

Rejected:
- **`meta.n_ctx_train`** (the first field OpenClaw looks at): in llama.cpp it means the context the model was
  trained with; filling it with the context in use would make the name untrue. OpenClaw finds `context_length`
  without it.
- **The model's maximum as the value.** On a Mac where memory fits less, an agent that trusted it would run into
  the refusal of point 1.

## Open
- Point 3 — `model.context_length` does not limit; the README says it is the context.
- Point 4 — an answer that runs past the context.
