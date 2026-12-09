# exp02 — exp01 with every added token named a control token

## 目的
exp01 left six markers as tokens on the Qwen tokenizers. transformers lets a tokenizer list its control tokens
in `chat_control_tokens`. If lmk sets that to the whole added-token list, is every marker in content text, and
are ordinary conversations still untouched?

## 对比基准
exp01 (same conversations, `chat_control_tokens` unset).

## 方法
`probe.py`: exp01's conversations and tokenizers, with `tok.chat_control_tokens = list(tok.added_tokens_encoder)`
set after loading. Per model: is `ordinary` identical to today's tokens; how many added-token ids `planted` has
against the same conversation with "x" as the tool result; does it decode to today's text.

## 预期（跑之前写）
1. `planted` equals `baseline-x` in added-token ids on all three models — no marker left (75%; I have not read
   how the setting combines with the template-derived set).
2. `ordinary` still identical to today's tokens on all three (85%).
3. No exception (80%).

## 运行
`../../../.venv/bin/python -I probe.py > raw/result.txt 2>&1`

## 结果
Run 2026-12-09, transformers 5.26.0, tokenizers only (`raw/result.txt`).

| | 27B | Qwen4 | Gemma 4 26B |
|---|---|---|---|
| `ordinary` identical to today's tokens | yes | yes | yes |
| `planted` added-token ids (with "x" as the tool result) | 22 (22) | 20 (20) | 29 (29) |
| `planted` decodes to today's text | yes | yes | yes |

All three expectations held: with every added token named a control token, none of the 33 (Qwen) / 24 (Gemma)
marker spellings in a tool result becomes a token, and ordinary conversations are untouched.

Not measured: as exp01.
