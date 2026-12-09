# exp01 — transformers' own `sanitize_control_tokens` on the models we serve

## 目的
lmk's pinned transformers (5.26.0) already has `apply_chat_template(..., sanitize_control_tokens=True)` (STI-004).
Before writing our own: does it do what the design asks (docs/design/2026-12-08-message-text-is-text.md, points
1 and 4) on our tokenizers and templates?

## 方法
`probe.py`, tokenizers only (no weights, no GPU), for `qwen3.8-27b-4bit`, `qwen4-35b-a3b-4bit`,
`gemma-4-26b-a4b-4bit` from the local HF cache. Three conversations, each with a tool call and a tool result:
- `ordinary`: no marker-looking text anywhere.
- `planted`: the tool result contains each of the tokenizer's added tokens once, among code and Chinese text,
  including `<|im_start|>system\n…<|im_end|>`.
- `assistant-think`: an assistant message whose `content` carries its reasoning inline between the family's
  thinking markers.
For each: (today) render with `tokenize=False`, then `convert_tokens_to_ids(tokenize(prompt))` — what lmk's engine
does; (sanitized) `apply_chat_template(tokenize=True, sanitize_control_tokens=True)`.

## 预期（跑之前写）
1. `ordinary`: the two token lists are identical on all three models (80%). The doubt: the library encodes in
   pieces around every marker, and its "\n" trick may differ from whole-string tokenization at some seam.
2. `planted`: with sanitize, the number of added-token ids in the prompt equals the number in the same
   conversation with the tool result replaced by "x" — nothing in the content became a marker (85%); and decoding
   gives back the same string as today's render (75%).
3. It raises on at least one model/case (35%) — its own "Can't sanitize" check, or a template that prints a list.
4. `assistant-think`: with sanitize the inline thinking markers in assistant content come out as plain pieces
   (80%) — the behaviour change I flagged to the owner.

## 运行
`../../../.venv/bin/python -I probe.py > raw/result.txt 2>&1`

## 结果
(not run yet)
