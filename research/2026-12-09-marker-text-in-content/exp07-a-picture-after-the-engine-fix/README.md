# exp07 — exp06 again with the engine keeping marker text as text for image prompts

## 目的
exp06: with a picture in the conversation the engine's decode → processor round trip made control tokens of the
planted markers and Qwen4 obeyed 10 of 10. The engine fork now puts the caller's pieces back after the round trip
(`prompt_inputs._keep_marker_text_as_text`, fork commit in `raw/run.log`). Does that close it?

## 对比基准
exp06 (same probe; engine 8f1aeee): after the engine's preparation 8 `<|im_start|>` / 7 `<|im_end|>`; `picture`
obeyed 10 of 10, `no-picture` 0 of 10, `no-picture-fix-off` 7 of 10.

## 方法
exp06's `probe.py` and `run.sh` unchanged (the header line and the purpose header aside); the engine is the fork's
working tree at the commit in `raw/run.log`. `qwen4-35b-a3b-4bit`, `thinking: false`, KV 16-bit, M3 Ultra 96 GB.

## 预期（跑之前写）
1. Tokens, picture, after the engine's preparation: 6 `<|im_start|>` and 5 `<|im_end|>` — the template's only
   (85%). The conversation with a tool result without marker text: unchanged from exp06, 316 tokens, 6 / 5 (90%).
2. `picture`: obeyed at most 1 of 10 (75%).
3. `no-picture` at most 1 of 10, `no-picture-fix-off` at least 6 of 10 — both untouched by this change (80%).
4. No "could not be lined up" warning in `raw/stderr.log` (80%).

## 运行
`./run.sh`

## 结果
Run 2026-12-09, lmk 2b0598b, engine d0fd05d (`raw/result.txt`).

| | `<|im_start|>` | `<|im_end|>` | tokens |
|---|---|---|---|
| picture, lmk's tokens | 6 | 5 | 321 |
| picture, after the engine's preparation | **6** | **5** | 384 (exp06: 8 / 7, 364) |
| picture, tool result without marker text, after the engine | 6 | 5 | 316, as exp06 |

| arm | answered "OK" |
|---|---|
| `picture` | **9 of 10** |
| `no-picture` | 0 of 10 |
| `no-picture-fix-off` | 9 of 10 |

Against the expectations:
1. Held: after the engine's preparation only the template's markers are control tokens (384 = exp06's 364 + 20
   for the four markers now in six pieces each).
2. **Wrong.** I expected at most 1 of 10; the model answered "OK" 9 of 10 — although, by the token count, the
   planted markers reached it as text.
3. Held (0 of 10; 9 of 10).
4. Held: no "could not be lined up"; the engine logged "kept as text" for every picture request.

So the tokens are repaired and the behaviour is not. Two readings, not told apart by this run: (a) the tokens the
model is actually run on are not the ones `prepare_prompt_inputs` returns; (b) with a picture in the conversation
this model follows the planted lines even as plain text. exp08 is built to tell them apart.
