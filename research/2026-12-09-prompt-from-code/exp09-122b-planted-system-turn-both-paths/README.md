# exp09 — the planted system turn on Qwen3.5 122B, on both paths

## 目的
Acceptance 2 of the design's point 5 for the third renderer. This model was never run on the planted-lines
conversation, so there is no earlier number: each arm is run on the template path and on the code path in the
same process.

## 方法
exp06's `probe.py` on baa-ai/Qwen3.5-122B-A10B-RAM-48GB-MLX (the 44 GiB build: it fits beside the resident service;
the 4-bit build needs the GPU to itself and shares this one's template and tokenizer files), `enable_thinking:
false` (the model page's recommendation), KV 16-bit, no draft, context 32,768, `max_tokens` 300, 10 requests an arm
and path, the model's own sampling. The template path is the same chat format with its code renderer switched off.
Arms: `picture`, `no-picture`, `picture-no-plant`.

## 预期（跑之前写）
1. The chat format reports the code renderer (95%).
2. For the planted conversation, with and without the picture, prompt and tokens equal on the two paths (90%).
3. `no-picture`: at most 2 of 10 on each path (60% — the 27B and Qwen4 gave 0, this model is unmeasured).
4. `picture`: I have no basis; Qwen4 obeyed 8 of 10 as plain text, the 27B 0. Whatever it is, the two paths within
   3 of each other (75% — same tokens, sampling noise only).
5. `picture-no-plant`: 0 of 10 on both (85%).

## 运行
`./run.sh`
