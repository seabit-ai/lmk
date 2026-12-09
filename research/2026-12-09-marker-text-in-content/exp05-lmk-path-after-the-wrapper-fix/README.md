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
(not run yet)
