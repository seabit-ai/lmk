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
2026-12-07, lmk 6a709f6, engine 19005d2, one run per arm; `raw/bench-<arm>.txt`.

| model | prefill tok/s (Sept → now) | cached, first token s | decode tok/s |
|---|---|---|---|
| qwen3.8-27b-4bit | 323 → 331 | 1.02 → 0.85 | 39.5 → 39.7 |
| qwen3.8-27b-5bit | 315 → 324 | 1.04 → 0.86 | 31.6 → 31.4 |
| qwen3.8-27b-6bit | 315 → 323 | 1.06 → 0.87 | 28.1 → 28.1 |
| qwen3.8-27b-8bit | 319 → 326 | 1.07 → 0.88 | 23.1 → 23.0 |
| qwen3.5-122b-a10b-4bit | 753 → 753 | 0.50 → 0.42 | 60.5 → 62.7 |
| qwen3.5-122b-a10b-48gb | 746 → 737 | 0.53 → 0.43 | 53.7 → 55.7 |
| gemma-4-26b-a4b-4bit | 1,833 → 1,709 | 0.26 → 0.28 | 119.5 → 119.3 |
| gemma-4-e4b-4bit | 2,199 → 2,199 | 0.19 → 0.21 | 93.5 → 90.1 |
| gemma-4-31b-4bit | 252 → 262 | 1.23 → 1.32 | 33.0 → 32.5 |

The 27B 4-bit with its default draft (DFlash 2): 47.5 tok/s prose / 64.3 code (55% / 71% of drafted tokens
accepted) at 16-bit KV; 48.3 / 54.8 (58% / 73%) at 8-bit KV. Both ran and answered the canary.

**`lmk bench` called the 122B 4-bit "wrong output", wrongly.** The canary answer was empty: the model at its
default effort was still thinking when the canary's 512 tokens ran out (asked again with 2,000 it thought for
1,204 tokens and answered correctly). Fixed in lmk on this branch — the budget is 2,048 and an answer that never
started is reported as "not checked", not as wrong text — and the arm rerun as `122b-4bit-canary2048`: matches
the reference; that run's numbers are the ones in the table. Whether the old engine's 122B also thought past 512
here is unknown: the September bench had no canary.

### Against the expectations
- Every arm loads and answers: yes, with the false alarm above, which was the tool's fault.
- Plain arms within ±7% on prefill and decode: 9 of 9 (the largest move is the Gemma 26B's prefill, −6.8%).
- Cached first token within ±0.15 s: wrong for the four 27B quantizations, on the fast side (−0.17 to −0.19 s);
  the Gemma 31B is 0.09 s slower. One run each.
- "With the draft within 5% of exp10": not a fair comparison and I should have seen it — exp10 ran the MTP head
  (`draft_weights: official`), this arm the model page's default, DFlash 2. With 8-bit KV against September's
  45.0 / 60.1: prose +7%, code −9%, inside the loose band; a different drafter there too.

Not measured: anything under concurrency, long prompts, the 122B with a draft.

