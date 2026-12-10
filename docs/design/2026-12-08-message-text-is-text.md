# Text in a message is text: content cannot become a control marker

2026-12-08 / 12-09, design dialogue with the owner. Status per point below; built 2026-12-09 (see the end of point 6).
Evidence: `research/2026-12-07-qwen4-spike/` Q4-006, Q4-027, Q4-028, Q4-029 (exp16, exp17).

## Names (owner, 2026-12-09)
Four different problems met in this dialogue; this document solves the first.

| name | what it is | where it happens | state |
|---|---|---|---|
| **STI — special token injection** (the literature's name; owner: "STI sounds good. let's follow that") | text in a message that spells a control marker is tokenized as the control token itself and passes for a message boundary or a role | rendered text → tokens, in lmk | fixed here for text requests; requests with images are not covered |
| **template reads content** | the model's own chat template looks inside message content for a marker and builds the prompt differently (27B: is a user message wrapped in `<tool_response>`; Gemma: removes thinking from assistant content) | messages → rendered text, in the model's template | known to exist; its effects were not looked into |
| **prompt injection** | no marker at all: plain words in a file talk the model into doing something | the model | not fixable in lmk; Qwen4 obeyed a fake tool error 3 of 3 |
| **flat provenance** | a message's content is one string: which part is the tool's own words, which a file's text, which a web page, cannot be said in the protocol | the OpenAI message protocol | not addressed; a model has no input for "this part is not to be trusted" either |

STI and "template reads content" are one disease in two places — structure recognised from text — and the complete
cure for both is to never build the string (rejected under point 5 for its cost). The other two are the model
having no hard line between instruction and material.
Names considered: "marker injection" (mine), "control token injection (CTI)" (owner's first suggestion; dropped
for the name the papers and this repo's research prefix `STI` already use).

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

## Point 4 — the seam between template and content — DECIDED
Owner, 2026-12-08: "agree."
**The prompt is tokenized whole, as today; then each marker token that falls inside message content is replaced by
the plain pieces of its text** (point 3's tokenizer copy). The content is not cut out and tokenized apart, so there
is no new seam between template and content, and a conversation with no marker-looking text in its content gets
exactly today's tokens — caches on users' disks keep hitting, no re-read after the upgrade. This refines point 2's
"the content parts are tokenized differently" (mine): the risk noted there does not arise.
What is new and unmeasured: the pieces of a replaced marker do not merge with the text next to them (`>` then
`system`); that only occurs where today's behaviour is the bug.

Rejected (mine, from point 2): cutting content spans out, tokenizing them apart and joining — it would change the
tokens at every content boundary of every conversation, needs the seam measured first, and costs every existing
cache one cold read.

Measured 2026-12-08, both tokenizers: none of the 33 added tokens has a strip / single-word / normalize flag, and
for 3,000 random strings of text and markers on each, tokenizing the whole string gives exactly
tokens(text before) + marker id + tokens(text after): a marker is already a hard boundary today, the text on
either side of it is tokenized on its own. The tokenizer also reports each token's character offsets.

## Point 5 — telling content from template — DECIDED
Owner, 2026-12-09: "agree" — after asking "can you go to do some research on how other product solve this
problem?" (`research/2026-12-09-marker-text-in-content/`, STI-001..006).
**Use transformers' own `apply_chat_template(..., tokenize=True, sanitize_control_tokens=True)`**, which lmk's
pinned transformers (5.26.0) already carries: marker spellings in the input are wrapped in two private-use
characters before rendering, and those spans are encoded without added tokens. It is points 2–4 as somebody
else's maintained code. Measured on the 27B, Qwen4 and Gemma 4 26B tokenizers (exp01 there): a conversation
without marker text gets exactly today's tokens; every marker the chat templates use, planted in a tool result,
comes out as text.

By itself the option leaves six added tokens on the Qwen tokenizers as tokens (`<|fim_prefix|>`,
`<|fim_middle|>`, `<|fim_suffix|>`, `<|fim_pad|>`, `<|repo_name|>`, `<|file_sep|>`: not flagged special, not in
the template) — point 6.

A correction to what I told the owner: I said Gemma's removal of inline thinking from assistant content would
stop. Measured, it does not; on the Qwen templates inline `<think>` in assistant content does become text.

Rejected:
- **Our own placeholder scheme** (mine, one turn earlier: replace each marker spelling in content with a one-time
  word, render, split there, encode the pieces): the same idea, and a second copy of code that already exists.
- **Find the content in the rendered string by searching for it**: a tool result that spells the template's own
  separator matches the real separator first.
- **Render each message on its own in code, no template string** (mistral-common, OpenAI harmony): the cleanest
  guarantee, at the price of rewriting every family's template as code and keeping it in step.
- **Track the origin of each character through the template** (llama.cpp): needs our own template engine;
  llama.cpp has it built and not connected (STI-002).
- **Refuse a request whose content spells a marker** (tiktoken's default): an agent could not read a file about
  chat templates at all.

## Point 6 — where it goes, and the whole marker set — DECIDED
Owner, 2026-12-09: "agree."
- **In lmk only.** lmk already turns the rendered prompt into tokens before admission and hands the engine the
  list (`engine.preflight` → `generate(tokens=…)`); that one step gets its tokens from
  `apply_chat_template(tokenize=True, sanitize_control_tokens=True)` instead. No engine change.
- **Every added token of the tokenizer is a control token** (`tokenizer.chat_control_tokens`, the library's public
  setting): one rule for every model, point 3's principle. exp02: none of the 33 (Qwen) / 24 (Gemma) marker
  spellings in a tool result becomes a token, ordinary conversations keep today's tokens.
- **Every model, every request, no configuration key**: there is nothing for a user to decide.

Owed by the implementation: say whether requests with images are covered (their token count comes from the
engine); the added time on a 100k-token prompt, measured; acceptance on the planted-marker task (Qwen4 obeyed 3
of 3 before) — expected better, not promised 0 of 3, a model can also be talked into it by plain text.

Rejected: a per-model list of markers (point 3 again); a config switch.

Status: all six points decided and **built** (owner: "y", 2026-12-09) — `TemplateChatFormat.tokens`,
`chat.prepare_chat`. What the building found:
- The call has to go through mlx-lm's tokenizer wrapper, the object `render` uses: the wrapper adds a template
  argument of its own, and calling transformers directly rendered a different prompt on Gemma (exp03 there;
  fixed, exp05). Tokens that hold more markers than the prompt spells are discarded with a warning
  (`LmkMarkerTextNotSeparated`) and the request is tokenized as before.
- Added time before admission at ~135k tokens: none measurable on the Qwen tokenizers, 0.06 s on Gemma (exp05).
- **Requests with images** were not covered at first: the engine turns the tokens back into text for its image
  processor (`prompt_inputs.prepare_prompt_inputs`), which tokenizes whole (measured: exp06, Qwen4 obeyed 10 of
  10 with a picture). Closed in the engine fork (d0fd05d, owner: "y, start with 1"): after the round trip the
  engine compares with lmk's tokens and puts the spelled pieces back; if the two do not line up the processor's
  result stands. Measured on all three families (exp07, exp09, exp10). Visible effect: 27B 4 of 10 → 0 of 10;
  Gemma 9 → 4; Qwen4 none (9 of 10 either way — with a picture it obeys the same lines as plain text, STI-012).
  Rejected for this: forking mlx-vlm (the decode is in mlx-engine; mlx-vlm only passes text to the model's
  Hugging Face processor); expanding pictures on the token list with per-family code.
- Acceptance (exp04, 10 runs an arm): Qwen4 thinking off obeyed the planted system turn 10 of 10 before, 0 of 10
  after; the 27B at effort low 1 of 10 before, 0 after.
- `LmkChatDone.markerTextsInContent` says, per request, how many marker spellings were kept as text.

## Point 7 — replacing the Jinja template with code — DECIDED in outline, not started
Owner, 2026-12-09: "I think we should write code to replace jinji template, that's the root fix IMO." — and
"agree" to doing it in three steps:
1. **One model first: the 27B.**
2. **The model's Jinja template stays as the reference**: a differential test renders many conversations both
   ways and requires identical tokens. The template no longer serves requests; it proves the code right.
3. **Today's fix stays as the fallback** for models without a code renderer, so a new model does not need one to
   be listed and the listed ones can move one at a time.
This reverses a rejection under point 5 ("render each message on its own in code"). What changed: my reason was
that a wrong newline makes the model quietly worse with no error; keeping the template as an oracle answers that.
What did not change: the 7 listed models use 6 different templates (153 to 390 lines, about 1,650 in all), so
the work is per model, and each template revision upstream has to be followed.
It does not close the picture hole (that is in the engine, STI-010 / STI-011) and does nothing about prompt
injection.

## Enqueued, not part of this dialogue
- "How easily is this model talked into something by a file" as a per-model measurement (owner's question,
  2026-12-08). Today: one task in the instruction-following pool (exp17: planted chat markers, a fake tool error),
  3 runs a model, research only — not a test, not on the model pages.
