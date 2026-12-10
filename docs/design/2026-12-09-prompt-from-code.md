# The prompt from code, not from the Jinja template

Status: dialogue in progress (owner + agent, 2026-12-09). Nothing here is built; a ruling is not a go.

Where this comes from: point 7 of [`2026-12-08-message-text-is-text.md`](2026-12-08-message-text-is-text.md). The owner's position
is that rendering the prompt in code is the root fix for STI (special token injection): today the template turns structured messages
into one string, and the tokenizer has to guess afterwards which marker spellings came from the template and which from message
content. The outline ruled there stands: the 27B first, the model's own template kept as the thing the code is compared against, and
today's fix (transformers' `sanitize_control_tokens`) kept as the fallback.

Names used here are the ones in that document's table (STI, template reads content, prompt injection, flat provenance).

## Point 1 — what the code renderer produces — DECIDED (B)

Facts.
- The string is where the structure is lost. A renderer that never builds one mixed string has nothing to guess afterwards.
  mistral-common and OpenAI's harmony work this way (STI-004, STI-009).
- A control marker is a hard boundary for the tokenizer: over 3,000 random strings per Qwen tokenizer, the tokens of
  `before + marker + after` equal tokens(before) + the marker's id + tokens(after) (measured in this dialogue, both Qwen tokenizers;
  Gemma not measured).
- Text that is not split by a marker can tokenize across the join: `user\n` followed by content is not always
  tokens(`user\n`) + tokens(content).

Ruling. The renderer returns a list of parts of two kinds:
- `Control(marker)` — goes into the prompt by its token id;
- `Text(str)` — encoded with added tokens switched off, so nothing in it can become a control token.

Parts break only at control markers. Template words and message content that sit between two markers are one `Text` part (adjacent
text is joined before encoding). The tokens are then the same as today's for every conversation that contains no marker spelling in
its content, which keeps the prefix cache and makes "same tokens as the template" a test anyone can run.

Added while building (agent's decision, flagged to the owner; research `2026-12-09-prompt-from-code`, PFC-001): where a `Text`
part spells a marker, the spelling is encoded on its own and the text on either side on its own — the cut transformers'
sanitizing makes — instead of the whole part at once. Both are plain text; they are different tokens. Cutting the same way keeps
conversations cached by the template path as hits and lets the equality test of point 3 cover conversations that spell markers too.

What this does not do: structure the template expresses in plain words (the role name after `<|im_start|>`, the words
`# Tools`) can still be spelled by content, exactly as today. That is prompt injection, not STI, and is outside this design.

Rejected.
- **A — encode template words and message content separately** (agent listed it, did not recommend it). No extra safety: the
  boundary that matters is the control token, and B already has it. It changes tokens at every join, which costs every user their
  cache once and removes the exact-equality test against the template.

## Point 2 — which models a code renderer serves — DECIDED

Facts.
- The 7 listed models use 6 distinct templates (about 1,650 lines together). A renderer is hand-written from one of them.
- Template-only commits to a model repo happen, by family (commit titles of the listed repos, read 2026-12-09; template files not
  diffed; the 27B 5bit/6bit repos not looked at): all three Gemma 4 repos have them (26B: 04-13 and 05-19; E4B and 31B: 07-23);
  none of the Qwen repos do (27B untouched since its 08-14 upload). The agent first said "templates get revised" without that
  split; the owner asked, and this is the checked version.
- A user's `model.path` can point at a copy with any template.
- Today's `Dialect` is chosen by features found in the template text.

Ruling. Each code renderer registers the SHA-256 of the full template text it was written from. At model load the template is
hashed once: a match uses the code renderer, anything else uses today's path (the template plus `sanitize_control_tokens`). The
startup log says which path is in use; `lmk status` gains nothing.

Cost: one registration per template revision; a user on an unregistered revision gets today's behaviour until it is added. For the
Qwen repos that cost has been zero so far; for Gemma it is real, one more reason Gemma comes later.

Rejected.
- **Choose by family features, as `Dialect` does** (agent listed, did not recommend). A revised template would be rendered in the
  old shape with no error — the model just gets worse.
- **Code renderer only, no fallback** (agent listed, did not recommend). A model with an unregistered template could not be served.

## Point 3 — proving the code renderer equals the template — DECIDED

Facts.
- Rendering the template needs only `jinja2` (in the venv), no model and no tokenizer.
- Unit tests have no model; integration tests have the real model and tokenizer; CI runs only the unit tests.
- By point 1, the parts of a code-rendered prompt joined in order should equal the template's string exactly.

Ruling.
- Unit tests: the template file is checked in as test data (the 27B's, 169 lines, Apache-2.0). For hand-written conversations
  covering every branch (system or not, tools or not, each thinking setting, thinking in history, tool calls single / several /
  with and without text, consecutive tool results, pictures and videos, string and list content) and for randomly generated ones,
  the joined parts equal the Jinja output.
- Integration tests: with the real tokenizer, the code renderer's tokens equal today's path's tokens for the same conversations.
- No comparison at run time.
- Conversations whose content spells a marker are a separate group: there the two paths may differ by design, and the assertion
  is "the spelling arrived as text", not equality.

Rejected.
- **Render both ways on every request and compare** (agent listed, did not recommend). There is no good action on a mismatch:
  trusting the template means the code renderer protects nothing; trusting the code makes the comparison a log line that costs a
  second render per request.
- **Compare only in integration tests** (agent listed, did not recommend). CI does not run them; a broken renderer would surface
  only before a merge.

## Point 4 — where the template reads content — DECIDED

Facts (the 27B template, read in full). Two places use the text of a message to decide or to transform:
1. `|trim` — each message's content loses leading and trailing whitespace.
2. "Is this a real user query" — a user message whose text starts with `<tool_response>` and ends with `</tool_response>` is not
   counted as one. Used for (a) which earlier thinking is kept, only when `preserve_thinking` is false, which lmk never passes, and
   (b) raising "No user query found" when no user message counts.

Ruling.
- `|trim` is copied: without it the tokens differ.
- "Is this a user query" is decided by `role`, not by text. A conversation with no user message still fails as before.
- **This is a deliberate departure from the template**, recorded here and locked by a unit test. For every conversation the
  template can render, the tokens are identical; the only difference is a conversation whose user messages all happen to be
  wrapped in `<tool_response>…</tool_response>` — the template raises, the code renders it.

Not checked: which HTTP status a client sees today when the template raises.

Rejected.
- **Copy everything, including the guess from text** (agent listed, did not recommend). Zero difference from the template, but it
  carries a named problem (template reads content) into new code to protect a calling style lmk's clients do not use — they send
  tool results as `role: "tool"`.

## Point 5 — rollout and acceptance — DECIDED

Facts.
- By points 1–4, a conversation with no marker spelling in its content gets the same tokens as today: caches, speed and model
  behaviour should not move.
- With marker spellings in content, today's path already measures 0 of 10 planted lines obeyed on the 27B, with or without a
  picture (exp04, exp09 of `research/2026-12-09-marker-text-in-content`). The code renderer cannot improve that number; what it
  buys is not depending on a switch that guesses.
- Done right, a user sees no difference.

Ruling.
- No configuration key. The renderer is used when the template hash matches (point 2). The way back, if something is wrong, is a
  release without the registration, not a setting.
- README and the model page do not change: they describe behaviour, and behaviour does not change. One startup log line (point 2).
- Acceptance, run under the 27B page's recommended configuration:
  1. the equality tests of point 3, unit and integration;
  2. the STI experiments again, text and picture: expected still 0 of 10;
  3. the three agent tasks with `tools`, several rounds, all correct;
  4. after deploying, the first request of an existing long conversation on the resident service still hits its cache (uncached
     token count in `LmkChatDone`) — direct evidence the tokens did not change;
  5. render time against today's, two numbers: a 30k-token and a 130k-token conversation.

Rejected.
- **A configuration key to choose the rendering path** (agent listed, did not recommend). A user has nothing to base that choice on,
  and every key is one more combination to test.
- **Off by default, turn on after watching** (agent listed, did not recommend). Nobody would turn it on.

## Point 6 — think tags spelled in an assistant message (Qwen3.5's template) — DECIDED (no cut)

Facts (research `2026-12-09-prompt-from-code`, PFC-005). Qwen3.5 122B's template, when an assistant message has no
`reasoning_content` and its text contains `</think>`, cuts the text there and treats what is before as thinking; thinking before
the last user message is not written at all. So an answer that merely mentions the tag loses its first half:
`"The tag </think> closes thinking. Answer: 4"` reaches the model as `" closes thinking. Answer: 4"`. Three candidates, each
with different tokens for such a message: the template file's reading (cut, trim newlines), the template path as released (cut,
the trimming defeated by the text marking), and no cut. No candidate keeps the released tokens without copying an accident.

Ruling (owner: "agree, 不切"). An assistant message's thinking is its `reasoning_content`; its text is its text, whatever it
spells. A second deliberate departure from a template, after point 4, on the same principle: structure decides, not characters.
Locked by a unit test.

Cost, accepted: a client that sends thinking back inline, as one string with the answer, has it shown to the model as answer
text (lmk's own responses carry thinking separately, so a client that returns them as received is unaffected); and a
conversation in which an assistant message spells `</think>` without `reasoning_content` gets different tokens than under
v0.8.3 from that message on — one cold read.

Rejected.
- **Cut as the template file does** (agent listed, did not recommend). Keeps a way to lose what the assistant said, to serve
  a calling style lmk's own responses do not produce.
- **Reproduce the released path's tokens** (agent listed, did not recommend). They come from the text marking breaking the
  template's own trimming — an accident, not a behaviour anyone chose.

## Not decided here

- The remaining templates. Each is its own piece of work and its own go. Done: the 27B's, Qwen4's and Qwen3.5 122B's (owner, 2026-12-09; research
  `2026-12-09-prompt-from-code`, PFC-002, PFC-004, PFC-006). Gemma last (point 2).
- Where the code lives and what it is called: an implementation matter, settled when building starts.
