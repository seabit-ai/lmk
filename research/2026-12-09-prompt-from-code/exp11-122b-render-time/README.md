# exp11 — time to build the prompt on Qwen3.5 122B's tokenizer: code against template

## 目的
Acceptance 5 of the design's point 5 for Qwen3.5 122B.

## 对比基准
exp05 (27B): 99 ms code / 89 ms template at 130k tokens. exp08 (Qwen4): 97 / 95 ms at 129k.

## 方法
exp05's `probe.py` with mlx-community/Qwen3.5-122B-A10B-4bit's tokenizer and `enable_thinking: false`; same
conversations (20 and 88 rounds), 7 repetitions. Tokenizer only. This template drops thinking before the last user
message, so the prompts are a little shorter than exp05's.

## 预期（跑之前写）
1. Tokens equal at both sizes (90%).
2. The code path within 1.3× of the template path at both sizes (75%).
3. Both under 0.2 s at the larger size (80%).

## 运行
`./run.sh`

## 结果
Run 2026-12-09, lmk d0212cb (`raw/result.txt`). Tokenizer only, nothing else running.

| conversation | prompt tokens | code path, median of 7 | template path, median of 7 | tokens equal |
|---|---|---|---|---|
| 42 messages | 34,634 | 21.7 ms | 22.5 ms | yes |
| 178 messages | 129,615 | 92.3 ms | 93.7 ms | yes |

Against the expectations: all three held. My remark under 方法 that the prompts would be shorter than exp05's was
wrong in size: this conversation has one user message, at the start, so every thinking block is after it and is
kept; the prompts are within 60 tokens of exp05's.
