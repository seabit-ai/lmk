# exp08 — time to build the prompt on Qwen4's tokenizer: code against template

## 目的
Acceptance 5 of the design's point 5 for Qwen4.

## 对比基准
exp05 (the 27B's tokenizer): 35k tokens 26 ms code / 22 ms template; 130k tokens 99 / 89 ms.

## 方法
exp05's `probe.py` with Qwen4's tokenizer (through mlx-lm's wrapper) and `enable_thinking: false`; the same
conversations (tool results of 3,000 characters cut from this repo's design documents, 20 and 88 rounds), 7
repetitions, median and minimum. Tokenizer only, no model loaded.

## 预期（跑之前写）
1. Tokens equal at both sizes (90%).
2. The code path within 1.3× of the template path at both sizes (65%).
3. Both under 0.2 s at the larger size (75%).

## 运行
`./run.sh`
