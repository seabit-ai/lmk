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

What this does not do: structure the template expresses in plain words (the role name after `<|im_start|>`, the words
`# Tools`) can still be spelled by content, exactly as today. That is prompt injection, not STI, and is outside this design.

Rejected.
- **A — encode template words and message content separately** (agent listed it, did not recommend it). No extra safety: the
  boundary that matters is the control token, and B already has it. It changes tokens at every join, which costs every user their
  cache once and removes the exact-equality test against the template.
