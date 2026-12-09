# exp05 — exp03 again after the fix: the new token path through mlx-lm's wrapper

## 目的
exp03 found the new path rendering a different prompt on Gemma. `TemplateChatFormat.tokens` now calls the same
tokenizer object as `render`. Same questions as exp03.

## 对比基准
exp03 (same probe; lmk ab0bdd2).

## 方法
exp03's `probe.py` unchanged; the lmk code under test is the working tree after the fix (commit in `raw/result.txt`'s
neighbour `raw/run.log`).

## 预期（跑之前写）
1. Ordinary conversation identical to before on all three, Gemma included (85%).
2. Added time under 0.1 s on all three at ~135k tokens (75%).
3. Planted: Qwen as exp03 (4 kept as text); Gemma 0 kept as text and tokens identical to before (85%).

## 运行
`PYTHONPATH=../../.. ../../../.venv/bin/python -P probe.py > raw/result.txt 2>&1`

## 结果
Run 2026-12-09, tokenizers only, M3 Ultra (`raw/result.txt`, commit in `raw/run.log`).

| | tokens | identical to before | tokenize (before) | tokens (now) | added |
|---|---|---|---|---|---|
| 27B | 137,440 | yes | 0.101 s | 0.091 s | none measurable |
| Qwen4 | 136,552 | yes | 0.089 s | 0.087 s | none measurable |
| Gemma 4 26B | 135,238 | yes | 0.069 s | 0.130 s | +0.06 s |

Planted: 27B and Qwen4 keep 4 as text, `<|im_start|>` count back to the ordinary conversation's, decodes to the
prompt; Gemma 0 kept as text, tokens identical to before. All three expectations held.

Not measured: a prompt with images (the engine turns the tokens back into text for its image processor, so such a
request is tokenized as before — read in `prompt_inputs.prepare_prompt_inputs`, not run).
