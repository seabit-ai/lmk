# exp19 — Qwen4's own MTP head as a draft model, through lmk

## 目的
Does speculative decoding with Qwen4-35B-A3B's own MTP head work on our engine at all, how many drafted tokens
does the model accept, and is decode faster than without it? The 0.8.0 listing ships Qwen4 without a draft.

## 对比基准
exp18 / the model page: no draft, thinking off, 16-bit KV — 69.7 tok/s prose (`lmk bench`, M3 Ultra 96 GB, one
request). The 27B with its MTP head: 39.7 → 45 prose / 55 code tok/s, 62% of drafted tokens accepted.

## 方法
1. The MLX conversions drop the head (0 `mtp.*` tensors in lmstudio's 4-bit; checked). The official
   `Qwen/Qwen4-35B-A3B` keeps 31 `mtp.*` tensors in shards 31–33 of 33 (9.75 GB; `model.safetensors.index.json`).
   Download those three and `config.json`, then `python -m mlx_vlm.split_mtp` (mlx-vlm 0.8.3 has a
   `qwen4_exp` splitter) → a standalone drafter, as released (bf16) and at 4 bits.
2. Engine: branch `lmk-qwen4` (worktree `.engine/mlx-engine-qwen4`), `MTP_MODEL_TYPES` gains `qwen4_exp_mtp`;
   whatever else it takes is written down under 结果.
3. A temporary lmk on port 1299: `model.repo` lmstudio 4-bit, `thinking: false`, `kv_cache_bits: 16`,
   `speculative_decoding: true`, `draft_weights:` the split folder. `lmk bench` (canary, prefill, cached, decode
   prose + code). Arms: `nodraft` (control, same day), `mtp-bf16`, `mtp-4bit`. Acceptance from `lmk status`.
4. The listing shape: a two-step chat **with `tools`** (CLAUDE.md: a draft that never engages on agent requests
   went unnoticed once), acceptance reported for that request on its own.

## 预期（跑之前写）
1. The splitter is registered for `qwen4_exp`, the config says `qwen4_moe`: auto-detection fails and
   `--model-type qwen4_exp` works (65%).
2. The head on disk is 1–2 GB in bf16 (the card says "2B of MTP head", the oQ4e repo says 0.86B logical weights;
   I do not know which) (50% for the range).
3. The engine as it is refuses the drafter by model_type (certain, read from the code). After adding the type,
   something else breaks before the first token — my first suspect is mlx-vlm's
   `validate_target_compatibility`, which wants a target model_type starting with `qwen4_exp` while ours says
   `qwen4_moe_text` (55%).
4. Once it runs: acceptance is above zero (70% — mlx-vlm ships this path; our 122B MoE zero was on 0.6.16 and
   never explained) and between 40% and 70% of drafted tokens (50%).
5. Speed: prose within ±10% of the control, code 10–30% faster (45%). The model is already cheap per step (3B
   active) and the head is a whole sparse-attention MoE layer, so I expect less than the 27B got. A slowdown on
   prose would not surprise me (30%).
6. Output with the draft, greedy, equals the output without it for the canary (80%; Qwen4 amplifies 1e-6
   differences, Q4-019, so longer greedy outputs may diverge — not a failure by itself).
7. With `tools` the draft engages (drafted > 0) (75%).

## 运行
`./run.sh split` then `./run.sh nodraft mtp-bf16 mtp-4bit`.

## 结果
2026-12-08. Stopped before the first token; steps 3–4 of the method did not run.

- **The head**: 31 `mtp.*` tensors, 1,717,249,536 bytes in bf16 (0.86B weights; the card's "2B" is not what is in the
  files). `fetch_mtp.py` takes only those byte ranges from shards 31–33 (84 s instead of 9.75 GB at ~2 MB/s).
  `split_mtp` without `--model-type` fails ("No native MTP tensors / registered splitter"), with
  `--model-type qwen4_exp` it writes the drafter: 1.6 GB as released, 461 MB at 4 bits (`raw/split-*.txt`).
- **Try 1** (`raw/serve-mtp-bf16-try1-refused-by-name.log`): mlx-vlm's `validate_target_compatibility` refuses the
  released model — "requires a Qwen4-Exp target model, got model_type='qwen4_moe_text'". Same check on mlx-vlm
  main (0.8.4) today. Replaced in the engine worktree by its substance (the hyper-connection stream count).
- **Try 2** (`raw/serve-mtp-bf16.log`): the model loads, the first request fails in the engine's round:
  `AutoregressiveMTPDraftModel.reset() got an unexpected keyword argument 'left_padding'`. Not a one-line fix: this
  head keeps its own sparse-attention cache, is prefilled from the target's hidden states for the whole prompt
  (`prefill_from_target_hidden`) and demands equal acceptance across a batch; the engine's round code speaks the
  Qwen3.5 head's interface (shared KV, no prefill).

### Against the expectations
1. Auto-detection fails, `--model-type qwen4_exp` works — yes.
2. 1–2 GB in bf16 — yes, 1.72.
3. Refused by name after adding the type — yes. What I did not foresee is the second wall behind it.
4–7. Not reached. exp20 measures the head in mlx-vlm's own loop instead.
