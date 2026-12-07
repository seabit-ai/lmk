# exp10 — the 27B's `lmk bench` with the draft on, engine moved onto mlx-vlm 0.8.3

## 目的
The fork's speculative verify was re-fitted onto mlx-vlm 0.8.3's cache transactions (Q4-020). The 27B is the
listed model whose decode speed depends on that code. Does its bench row move?

## 方法
The 512 arm of `research/2026-11-01-sink-mask-review/exp06-bench-with-draft-2048-vs-512`, unchanged: same model
snapshot (lmstudio-community Qwen3.8-27B-MLX-4bit), same config (effort low, KV 16-bit, speculative decoding with the
official MTP head, max_parallel 2), same bench seed 20261101, fresh cache dir, temporary lmk on port 1299, one run.
Only the engine differs: the `lmk-qwen4` worktree (merge with upstream bfe8e16 + the re-fit) instead of e863778.
Machine: Apple M3 Ultra 96 GB; the resident lmk is up but idle; nothing else measured at the same time.

## 对比基准
SMR exp06, 512 arm (engine e863778, 2026-11-01): prefill 314 tok/s · cached prefill 53k tok/s, first token 0.94 s ·
decode prose 41.2 tok/s (48% accepted) · code 54.9 tok/s (74% accepted) · answer matches the reference.

## 预期（跑之前写）
- Answer matches the reference; prefill and cached prefill within 3% of the baseline (80%: exp02/exp03 already saw
  the 27B read at the same speed on the new stack).
- Acceptance within 2 points of 48% / 74% (70%). Greedy drafting and greedy verify are the same algorithm; a
  different mlx-vlm can flip a near-tie and send the text down another path, so not "identical".
- Decode within 5% of 41.2 / 54.9 (55%). If I am wrong I expect to be wrong on the slow side: the caches now
  keep every position's recurrent state for the whole block in every gated-delta layer, where our recorder kept
  only the inputs and recomputed the accepted prefix on a rollback.

## 运行
`./run.sh` (from anywhere; needs the resident service idle only for clean timing).

## 结果
One run, 2026-12-07, engine worktree at c720f1e + the re-fit uncommitted (committed unchanged as 19005d2). `raw/bench.txt`.

| | SMR exp06 (e863778, 2026-11-01) | exp10 (19005d2) | change |
|---|---|---|---|
| answer | matches the reference | matches the reference | |
| prefill, 4,062 tokens | 314 tok/s | 330 tok/s | +5% |
| cached prefill (3,840 from disk) | 53k tok/s, first token 0.94 s | 56k tok/s, first token 0.87 s | −0.07 s |
| decode, prose | 41.2 tok/s (48% accepted) | 43.0 tok/s (49%) | +4% |
| decode, code | 54.9 tok/s (74% accepted) | 58.2 tok/s (75%) | +6% |

Against the expectations: the answer and the acceptance held. Prefill (+5%) and code decode (+6%) fell outside my
bands, both on the fast side — I had guarded the slow side for decode. One run each, five weeks apart, so a few
percent is not a measured speed-up; what the run supports is "the row did not get worse". Not measured: KV 8-bit
with the draft (the model page's combination) under bench, DFlash under bench, more than one request at a time.
