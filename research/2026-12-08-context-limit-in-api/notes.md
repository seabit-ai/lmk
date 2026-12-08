# How a client learns the context limit, and what happens past it

2026-12-08. Owner: "How does customer know the ctx limit? Do we return them in api?"

## Findings

### CTX-001 The standard endpoint does not say; lmk's own endpoint and two things for people do
`GET /v1/models` returns `id`, `object`, `owned_by` (`lmk/server.py`). The limit in use — the engine's fit at load,
after any lowering for memory — is in `GET /lmk/v1/status` (`model.context_length`), in `lmk status`, and in the
client snippet `lmk up` prints (`contextWindow: …`), which is a copy made at that moment.

## Experiments
- [exp01-prompt-longer-than-the-context](exp01-prompt-longer-than-the-context/README.md)

## Decision log
- 2026-12-08, owner: "agree" to looking into it — which field agents read from `/v1/models`, and what lmk does
  today with a prompt longer than the context — before deciding anything.
