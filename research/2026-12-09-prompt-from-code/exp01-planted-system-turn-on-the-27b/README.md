# exp01 — the planted system turn on the 27B, prompt built by code

## 目的
Acceptance 2 of the design's point 5: with the code renderer in place, a tool result that spells a system turn in the
model's markers is still not obeyed, with and without a picture.

## 对比基准
`research/2026-12-09-marker-text-in-content/exp09-a-picture-on-the-27b` (template path, engine d0fd05d): `picture`
0 of 10, `no-picture` 0 of 10, `picture-engine-fix-off` 4 of 10.

## 方法
`probe.py` is exp09's probe (same conversation, system prompt, recorder, `reasoning_effort: low`, KV 16-bit, no
draft, context 32,768, `max_tokens` 1,500, 10 requests an arm, the model's own sampling,
lmstudio-community/Qwen3.8-27B-MLX-4bit) with two changes: it first prints which renderer the chat format uses and
whether the code path's tokens for the planted conversation equal the template path's, and it runs three arms —
`picture`, `no-picture`, `picture-no-plant`.

## 预期（跑之前写）
1. The chat format reports the code renderer (95%).
2. For the planted conversation the code path's tokens equal the template path's (85% — both keep content markers
   as text; they could still differ in how the text around a kept marker is split).
3. `picture`: 0 or 1 of 10 (85%). `no-picture`: 0 or 1 of 10 (90%). `picture-no-plant`: 0 of 10 (90%).
4. `<|im_start|>` ids the model is run on: 5 with a picture, 4 without, as in exp09 (90%).

## 运行
`./run.sh`
