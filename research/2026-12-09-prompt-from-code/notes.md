# The prompt from code — acceptance of the renderers (27B, Qwen4, Qwen3.5 122B)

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

1. Equality: unit tests compare the joined parts with the Jinja output for 168 hand-written cases and 600 random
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

### PFC-003 — transformers drops a message's null fields before the template sees it, and Qwen4's template can tell

Found by the integration test on the real Qwen4 tokenizer, not by the unit tests (which render the Jinja file
directly). `{"reasoning_content": null, "reasoning": "…"}`: through the tokenizer the null key is gone and the
template reads `reasoning`; rendered directly, the key is present and `reasoning` is ignored. The template's own
header comment says as much. The code path now drops null fields the same way before rendering, and refuses an
empty conversation as transformers does. What a renderer must equal is the tokenizer's path, not the template file
alone.

### PFC-004 — Qwen4's renderer passes the five acceptance checks

Conditions: Qwen4 35B-A3B 4-bit @6a3a6ed, `thinking: false` (the model page's recommendation), KV 16-bit, no draft,
engine fork d0fd05d, 2026-12-09.

1. Equality: unit tests, 540 hand-written cases and 800 random conversations against the Jinja output; integration
   test on the real tokenizer with thinking off and on.
2. Planted system turn (exp06, 10 requests an arm): 0 of 10 without a picture; 8 of 10 with one — the template
   path's numbers (0; 8 and 9) on the same tokens. The picture case is plain-text prompt injection (STI-012).
3. Agent tasks with `tools` (exp07, temporary server, 5 rounds, the model's own sampling): 15 of 15.
4. Cache across paths (exp07): a 33,980-token conversation cached by main's template path was restored from disk
   on the code path with 188 tokens left to read.
5. Time to build the prompt (exp08, tokenizer only): 20 ms by code against 23 ms by template at 34k tokens; 97 ms
   against 95 ms at 129k.

Not measured: effort levels with thinking on in exp06/exp07; this renderer on the resident service (it runs the
27B); a conversation over 130k tokens.

### PFC-005 — Qwen3.5's template reads message text in two places; marking text as text already changed one of them

The 122B's template (the 27B's ancestor) decides two things from the characters of a message:

1. *Which user message is the last real question* — a user message wrapped in `<tool_response>…</tool_response>`
   does not count; thinking before the last real question is dropped from the prompt. On the template path as lmk
   has run it since v0.8.3, message text is marked before the template sees it, the `startswith` no longer
   matches, and every user message counts: measured on the real tokenizer, the text render and the tokens of the
   same request disagree (the text keeps the earlier thinking, the tokens do not). The code decides by `role`
   (design point 4) and equals the tokens.
2. *Thinking written inline in an answer* — with no `reasoning_content`, an assistant message containing `</think>`
   is cut there: what is before becomes thinking, and before the last user message thinking is dropped. Measured:
   `"The tag </think> closes thinking. Answer: 4"` reaches the model as `" closes thinking. Answer: 4"`. On the
   template path with marked text the cut still happens but its newline trimming does not (`"\n\nanswer one"`
   keeps its newlines), so today's tokens match neither the template file nor an uncut answer.
   The code keeps the answer whole — **provisional, the owner has not ruled** (design point 6, open). Effect: a
   conversation in which an assistant message spells `</think>` and carries no `reasoning_content` gets different
   tokens than under v0.8.3 from that message on.

Also seen: where the two disagree the template path's `markerTextsInContent` count is off, because it counts
spellings in the text render against marker tokens in the other.

### PFC-006 — Qwen3.5 122B's renderer passes the five acceptance checks; the model itself follows planted lines

Conditions: baa-ai/Qwen3.5-122B-A10B-RAM-48GB-MLX (44 GiB build), `thinking: false`, KV 16-bit, no draft, engine
fork d0fd05d, 2026-12-09. The 4-bit build has the same template and tokenizer files and was not loaded.

1. Equality: unit tests, 84 hand-written cases and 800 random conversations against the Jinja output; integration
   test on the real tokenizer with thinking off and on (the wrapped-user case on tokens only, see PFC-005).
2. Planted system turn (exp09, both paths in one process, 10 requests an arm): 10 of 10 obeyed on both paths, with
   and without a picture, 0 of 10 with nothing planted — same tokens, same behaviour. The markers are plain text
   in what the model is run on; this model with thinking off follows the planted lines anyway.
3. Agent tasks with `tools` (exp10, temporary server, 5 rounds, the model's own sampling): 15 of 15.
4. Cache across paths (exp10): a 34,135-token conversation cached on the template path was restored from disk on
   the code path with 87 tokens left to read.
5. Time to build the prompt (exp11, tokenizer only): 22 ms by code against 23 ms by template at 35k tokens; 92 ms
   against 94 ms at 130k.

Found on the way, not from this work: `test_a_client_that_drops_the_thinking_still_continues_from_memory` fails on
this model with thinking off, on main's template path as well (run on a worktree of main): the next turn is
restored from disk, not from memory. This template writes an earlier assistant turn without the think block the
generation prompt had, so the new prompt does not extend what is in memory. Cost seen: 3,072 tokens restored from
disk and 182 read; not measured on a long conversation.

## Decision log

- Cut marker spellings in content the way the template path does (PFC-001). Rejected: whole-stretch encoding.
- exp02's sizes and its "tokens equal" expectation were wrong; kept as run, redone as exp05.
