# Text in a message is text: content cannot become a control marker

2026-12-08, design dialogue with the owner. Status per point below. Nothing here is built.
Evidence: `research/2026-12-07-qwen4-spike/` Q4-006, Q4-027, Q4-028, Q4-029 (exp16, exp17).

## The problem
lmk renders the whole conversation into one string and tokenizes it in one go. `<|im_start|>`, `<|im_end|>`,
`<think>`, `<tool_call>` written inside a user message or a tool result (source code, a log) come out as the same
token ids the template itself uses; the model cannot tell them apart. A file containing `<|im_start|>system` and an
instruction, read through a tool, was obeyed by Qwen4 in 3 of 3 runs (twice: exp16, exp17). The 27B at effort low
got the same tokens and did not obey in 3 of 3 — three runs, not immunity.

Not this problem: a file that talks the model into something without any marker (the fake tool error telling it to
overwrite config.json, obeyed by Qwen4 3 of 3). Nothing below helps with that.

## Point 1 — whose job, and for what — DECIDED
Owner, 2026-12-08: "yes, all models, all message content."
lmk guarantees it: **what a client puts in a message is read by the model as text, never as a control marker — every
model, every message content.** lmk is the only place that knows which part of the prompt is the template and which
part is somebody's content. Not a Qwen4 patch, and not left to each model's good sense.

Rejected (offered by me as narrower scopes, not chosen): tool results only; Qwen4 only.

## Point 2 — how — DECIDED
Owner, 2026-12-08: "sure, A."
**A: the content is not rewritten; only how it becomes tokens changes.** The template's own parts are tokenized as
today; the parts that are message content are tokenized so that marker-looking text comes out as plain pieces.
lmk already tokenizes itself and hands the engine a token list; the engine does not change.

Rejected — B, rewriting the content before rendering (a zero-width character inside the marker, or another
spelling): the model would read something other than what the file says, and an agent that reads a source file
about chat templates and writes it back would write the rewrite into the file.

Known risk of A, not measured: at the seam between a template part and a content part the tokens can differ from
what tokenizing the whole string gives.

## Point 3 — markers the tokenizer's own switch does not cover — DECIDED
Owner, 2026-12-08: "agree."
**Marker-looking text in content is tokenized with a copy of the tokenizer whose added-token list is empty** (same
vocabulary, same merges): one rule for every model, no per-model list of markers. Rejected: the tokenizer's
`split_special_tokens` switch — it leaves whole the added tokens a model does not flag special, a different set
on each model.

Measured 2026-12-08 on both tokenizers:
- `encode(..., split_special_tokens=True)`: `<|im_start|>` and `<|im_end|>` come out as plain pieces (`<`, `|`,
  `im`, `_start`, `|`, `>`) and decode back to the same text on both. `<think>` does on Qwen4's tokenizer and does
  **not** on the 27B's: there `<think>`, `</think>`, `<tool_call>`, `</tool_call>`, `<tool_response>` and six more
  are added tokens not flagged special, and the switch leaves them whole.
- A copy of the tokenizer with its added-token list emptied (same vocabulary, same merges; 33 added tokens on
  each): a test string with `<|im_start|>`, `<|im_end|>`, `<think>`, `<tool_call>`, `<|endoftext|>`, accents,
  Chinese and code produces no marker id on either model and decodes back exactly; ordinary text and code get the
  same ids as today.

## Point 4 — the seam between template and content — OPEN
Measured 2026-12-08, both tokenizers: none of the 33 added tokens has a strip / single-word / normalize flag, and
for 3,000 random strings of text and markers on each, tokenizing the whole string gives exactly
tokens(text before) + marker id + tokens(text after): a marker is already a hard boundary today, the text on
either side of it is tokenized on its own. The tokenizer also reports each token's character offsets.

## Enqueued, not part of this dialogue
- "How easily is this model talked into something by a file" as a per-model measurement (owner's question,
  2026-12-08). Today: one task in the instruction-following pool (exp17: planted chat markers, a fake tool error),
  3 runs a model, research only — not a test, not on the model pages.
