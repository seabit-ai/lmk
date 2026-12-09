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
Run 2026-12-09, transformers 5.26.0 (lmk's pin), tokenizers only. `raw/result.txt`; follow-up `survivors.py` →
`raw/survivors.txt` (it imports `probe.py`, so its output starts with the same table again).

| | 27B | Qwen4 | Gemma 4 26B |
|---|---|---|---|
| `ordinary`: tokens identical to today's | yes (392) | yes (251) | yes (138) |
| `planted`: added-token ids, today → sanitized (same conversation with "x" as the tool result) | 57 → 28 (22) | 55 → 26 (20) | 53 → 29 (29) |
| `planted`: decodes to today's text | yes | yes | yes |
| raised | no | no | no |
| `assistant-think`: inline thinking markers in assistant content | become text | become text | unchanged: the template still removes the thinking, as today |

Against the expectations:
1. Held on all three.
2. **Half wrong.** Decoding held. "Nothing in the content became a marker" held on Gemma only. On both Qwen
   tokenizers six marker texts written in a tool result are still tokens: `<|fim_prefix|>`, `<|fim_middle|>`,
   `<|fim_suffix|>`, `<|fim_pad|>`, `<|repo_name|>`, `<|file_sep|>` — added tokens that are not flagged special and
   do not occur in the chat template, which is the set the library leaves alone by its own rule (STI-004). Every
   marker the chat template uses (`<|im_start|>`, `<|im_end|>`, `<think>`, `<tool_call>`, `<tool_response>`, …)
   came out as text.
3. It did not raise (I gave that 35%).
4. Held on the two Qwen models; on Gemma the template's own removal of thinking from assistant content still
   works with the option on — I expected it to stop. Why was not looked into.

Not measured: a prompt with images; the token ids at a seam where content directly follows a marker without the
newline these templates put there; speed on a 100k-token prompt; any effect on a model's answers.
