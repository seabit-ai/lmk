# exp22 — 8-bit KV on Qwen4 in mlx-vlm's own loop: what does it cost in read speed, what does it save?

## 目的
Before building 8-bit KV for Qwen4 into the engine (a batched quantized sparse-attention cache, disk records,
the fit formula): is it worth having? Read from the code, not run: with quantized keys mlx-vlm's sparse
attention cannot use its indexed kernel (`select_qsa_execution_plan` returns `DENSE_UNSUPPORTED` when keys are
not a plain array) and falls back to dense attention under a mask. Qwen4's point is reading fast (1,424 tok/s).

## 对比基准
The same script with the KV cache left in float (16-bit), same process settings, same prompts.

## 方法
`probe.py`: mlx-vlm 0.8.3 `stream_generate`, lmstudio 4-bit Qwen4, thinking off, greedy, 64 new tokens; prompts
of about 4k, 32k and 128k tokens (the same English filler repeated, a question at the end); arms `kv16`
(default) and `kv8` (`kv_bits=8, quantized_kv_start=0`: 8-bit from the first token, mlx-vlm's
`QSAQuantizedKVCache`). Per run: prefill tok/s, decode tok/s, MLX peak and active memory after generation, the
cache's own byte count by class. One process per arm and length. M3 Ultra 96 GB, nothing else generating.

## 预期（跑之前写）
1. `kv8` runs in mlx-vlm's single-request loop (80%).
2. Prefill with `kv8` is slower, and more so with length: within 20% at 4k (50%), under half the `kv16` speed at
   128k (65%) — the dense fallback scores every key for every query.
3. Decode: `kv8` within 15% of `kv16` (60%; single-token decode is dense in both).
4. Cache bytes per token: `kv8` saves less than half (60%) — the indexer keys stay in float, and Qwen4's float
   cost is already 25.6 KB a token against the 27B's 65.5.
5. The first 64 greedy tokens differ between the arms at some length (60%; Q4-019's amplification).

## 运行
`./run.sh`

## 结果
2026-12-08, lmk 5f75ffe, mlx-vlm 0.8.3, M3 Ultra 96 GB, one generation at a time; `raw/<arm>-<length>.json`.

| prompt tokens | prefill tok/s, 16-bit → 8-bit | decode tok/s | cache bytes per token | sparse-attention cache | MLX peak GiB |
|---|---|---|---|---|---|
| 3,864 | 1,231 → 1,296 (+5%) | 61.8 → 61.2 | 41,721 → 31,544 | 92 → 55 MiB | 32.06 → 32.06 |
| 30,981 | 1,555 → 1,381 (−11%) | 50.3 → 52.0 | 26,013 → 16,335 | 707 → 421 MiB | 32.99 → 34.01 |
| 124,745 | 1,464 → 635 (−57%) | 38.0 → 32.6 (−14%) | 24,308 → 14,694 | 2,830 → 1,687 MiB | 37.12 → 41.74 |

(prefill = prompt tokens / seconds to the first token. Bytes per token include 62 MiB of recurrent state that
does not grow, which is why the short prompt looks expensive.)

- **8-bit KV saves about 40% of the cache (9.6 KB a token at 125k: 1.1 GB) and costs more than half the read
  speed there**; the loss grows with length (none at 4k, 11% at 31k, 57% at 125k). Longer was not run.
- The peak during the run is *higher* with 8-bit (41.7 against 37.1 GiB at 125k); the memory at rest is 1.1 GiB lower.
- Answers: all six name the right coaster and cargo. At 31k the 8-bit run adds a wrong detail the 16-bit run
  has right (477 tons; the entry says 503). One prompt, one run: an observation, not a rate.

### Against the expectations
1. Runs — yes. 2. Within 20% at 4k — yes; under half at 128k — yes (43%). 3. Decode within 15% — yes (−14% at 125k).
4. Saves less than half — yes, 40%. 5. Greedy tokens differ at some length — yes, at 31k only.
I did not expect the higher peak.

### What this says about the engine work
The slowdown is in mlx-vlm's design, not in wiring: its indexed sparse kernel takes plain float keys, a quantized
cache falls back to dense attention under a mask. Building our batched cache, disk records and fit formula on
top would ship that slowdown. What 8 bits would buy: on a 48 GB Mac the window is 129k at 16-bit; at 14.7 KB a
token instead of 24.3 it would be roughly 1.6 times that — at well under half the read speed over most of it.
Not started.
