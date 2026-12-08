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

## Point 2 — how — OPEN
Measured 2026-12-08 on both tokenizers (`encode(..., split_special_tokens=True)`): `<|im_start|>` and `<|im_end|>`
come out as plain pieces (`<`, `|`, `im`, `_start`, `|`, `>`) and decode back to the same text on both. `<think>`
does on Qwen4's tokenizer and does **not** on the 27B's (it stays one token there): one flag does not cover every
marker on every model.
