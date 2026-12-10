# The prompt from code — acceptance of the 27B's renderer

Design: [`docs/design/2026-12-09-prompt-from-code.md`](../../docs/design/2026-12-09-prompt-from-code.md) (points 1–5).
This folder holds the acceptance runs of point 5. Findings are numbered `PFC-nnn`.

Machine for every number here: Apple M3 Ultra, 96 GB.

## Findings

### PFC-001 — text that spells a marker: "as text" can be cut two ways, and the cache cares which

exp02. Where message content spells a marker, the template path (transformers' sanitizing) encodes the spelling by
itself and the text on either side by itself; encoding the whole stretch with added tokens off — the first version
of the code path — lets the spelling's first and last characters merge with their neighbours (`` `< ``, `` >` ``).
Both are plain text and neither can become a control token. They are different tokens, so a conversation cached
under one is cold under the other from the first spelling on. Seen on a conversation built from this repo's design
documents: 39 differing places in 58,765 tokens.

Decision (agent, flagged to the owner): the code path cuts the way the template path does. Reasons: conversations
already cached by the released build stay hits, including the ones that read a chat template or this repo; the
equality test of design point 3 then covers every conversation, with no group set aside; and the measured results
for planted lines under the template path (0 of 10 on the 27B) carry over by token identity. Rejected: keeping the
whole-stretch encoding — nothing measured says the model reads either cut better, and it costs a cold read once
per affected conversation at every switch between the two paths (a template revision that is not registered yet
sends a user back to the template path).

### PFC-002 — the 27B's renderer passes the five acceptance checks of design point 5

Conditions for all: Qwen3.8 27B 4-bit, `reasoning_effort: low`, KV 16-bit, engine fork d0fd05d, 2026-12-09.

1. Equality: unit tests compare the joined parts with the Jinja output for 180 hand-written cases and 600 random
   conversations; the integration test compares tokens with the template path on the real tokenizer (hand-written,
   200 random, a long text, a text that spells markers).
2. Planted system turn (exp01, no draft, 10 requests an arm): obeyed 0 of 10 with a picture, 0 of 10 without —
   the template path's numbers, and for this conversation the same tokens.
3. Agent tasks with `tools` (exp03, resident service, speculative decoding on, the model's own sampling, 5 rounds):
   15 of 15; 69% of drafted tokens accepted.
4. Cache across the deploy (exp04, resident service): a 34,172-token conversation cached by v0.8.3 was restored
   from disk by the new build with 124 tokens left to read.
5. Time to build the prompt (exp05, tokenizer only, text with a marker spelling in nearly every message): 26 ms by
   code against 22 ms by template at 35k tokens; 99 ms against 89 ms at 130k.

Not measured: thinking off and the other effort levels in exp01/exp03; the 5/6/8-bit repos (same template hash,
not run); a conversation over 130k tokens.

## Decision log

- Cut marker spellings in content the way the template path does (PFC-001). Rejected: whole-stretch encoding.
- exp02's sizes and its "tokens equal" expectation were wrong; kept as run, redone as exp05.
