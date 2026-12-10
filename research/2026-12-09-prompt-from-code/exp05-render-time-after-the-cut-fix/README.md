# exp05 — time to build the prompt, after the code path cuts marker spellings as the template path does

## 目的
exp02 again: its tokens differed (PFC-001, since changed in the code) and its conversations were twice the size
meant. Acceptance 5 of the design's point 5.

## 对比基准
exp02 (lmk bc926fe): 59k tokens 50 ms code / 47 ms template; 253k tokens 244 / 175 ms; tokens not equal.

## 方法
exp02's `probe.py` with one change: tool results of 3,000 characters instead of 6,000, so 20 rounds is about 30k
tokens and 88 rounds about 130k. The text is still this repo's design documents, which spell markers throughout —
so every tool result takes the slower branch that cuts around the spellings. lmk at the commit `run.log` names.

## 预期（跑之前写）
1. Tokens equal at both sizes (85%).
2. Code path slower than the template path at both sizes (65%), by less than 2× (70%): this text is the worst case
   for the code path, a marker spelling in nearly every message.
3. Both paths under 0.2 s at about 130k tokens (75%).

## 运行
`./run.sh`

## 结果
Run 2026-12-09, lmk 63bd845 (`raw/result.txt`). Tokenizer only, M3 Ultra, the integration suite had just finished
and nothing else was running.

| conversation | prompt tokens | code path, median of 7 | template path, median of 7 | tokens equal |
|---|---|---|---|---|
| 42 messages | 34,658 | 25.8 ms | 22.4 ms | yes |
| 178 messages | 129,555 | 98.9 ms | 89.0 ms | yes |

Against the expectations: all three held. The code path is 11–15% slower on this text, 10 ms at 130k tokens.

Not measured: a conversation with no marker spellings (the code path's fast branch only); other tokenizers; the
share of this time that is rendering and the share that is encoding.
