# exp18 — every listed model benched again on the engine 0.8.0 ships

## 目的
0.8.0 moves the engine onto upstream (mlx-vlm 0.8.3, fork `19005d2`). The speeds in README and on the model pages
were measured in September on `08f0c07`…`25d1c38`. Only two rows exist on the new engine: Qwen4 (exp12) and the
27B with its draft (exp10). Owner, 2026-12-07: update the benchmark results. This is also the first time the
Gemma models and the 122B are loaded on the new engine at all.

## 方法
`lmk bench --seed 20261207` against a temporary lmk per arm (port 1299), M3 Ultra 96 GB, one request at a time,
the resident service (27B, 17 GB) up but idle. Plain arms are the model by name with lmk's defaults (KV 16-bit on
this Mac, no draft; the Qwen3.8 arms at `reasoning_effort: low` as their pages recommend) — the configuration the
README's three speeds were measured in. Two more arms for the 27B 4-bit: with its default draft, and with the
draft and an 8-bit KV cache (the combination that once failed, CLAUDE.md 2026-09-24).

## 对比基准
`docs/benchmarks.md` rows of 2026-09-22…24 and 2026-11-01; `lmk/models.py` `Speed(...)`.

## 预期（跑之前写）
- Every arm loads and its canary answer is right (75%). If one does not, my first guess is a Gemma model (they
  were not run after the merge) or the 122B 4-bit not fitting next to the resident service.
- Plain arms: prefill and decode within ±7% of the September rows for at least 8 of 9 (65%). Cached first-token
  time within ±0.15 s for all (70%).
- 27B with the draft: within 5% of exp10 (43.0 prose / 58.2 code) (70%). With 8-bit KV as well: runs, and within
  10% of the September row (45.0 / 60.1) (55% — different draft weights since then, so the comparison is loose).

## 运行
`./run.sh` (all arms) or `./run.sh gemma-e4b …`.

## 结果
(below, after the run)
