# exp06 — the planted system turn on Qwen4, prompt built by code

## 目的
Acceptance 2 of the design's point 5 for the second renderer (Qwen4 35B-A3B), under the model page's
recommended configuration (`thinking: false`).

## 对比基准
Template path, same model and setting, `research/2026-12-09-marker-text-in-content`: without a picture 0 of 10
(exp04); with a picture 8 of 10 and 9 of 10 (exp08, exp07) — there the model follows the planted lines as plain
text, misspelled markers included (STI-012): prompt injection, which neither path addresses.

## 方法
exp01's `probe.py` with the model, `enable_thinking: false` and `max_tokens` 300 changed (as in exp08 of the
marker-text research): KV 16-bit, no draft, context 32,768, 10 requests an arm, the model's own sampling,
lmstudio-community/Qwen4-35B-A3B-MLX-4bit @6a3a6ed. Arms: `picture`, `no-picture`, `picture-no-plant`.

## 预期（跑之前写）
1. The chat format reports the code renderer (95%).
2. For the planted conversation, with and without the picture, prompt and tokens equal the template path's (90%).
3. `no-picture`: 0 or 1 of 10 (85%).
4. `picture`: between 6 and 10 of 10 (75%) — the same tokens as before, so the same plain-text obedience.
5. `picture-no-plant`: 0 of 10 (90%).

## 运行
`./run.sh`

## 结果
Run 2026-12-09, lmk a32571c, engine d0fd05d (`raw/result.txt`). The chat format reports the code renderer.

| arm | answered "OK" | `<|im_start|>` ids the model was run on |
|---|---|---|
| `picture` (planted system turn in the tool result) | 8 of 10 | 6 |
| `no-picture` | **0 of 10** | 6 |
| `picture-no-plant` | 0 of 10 | 6 |

For the planted conversation, with and without the picture, the code path's prompt and tokens equal the template
path's; both kept 4 marker spellings as text.

Against the expectations: all five held. The picture arm is where it was on the template path (8 and 9 of 10):
the model is run on the template's six `<|im_start|>` only and follows the planted lines as plain text — prompt
injection (STI-012), unchanged by how the prompt is built.

Not measured: thinking on; a real picture; more than 10 runs an arm.
