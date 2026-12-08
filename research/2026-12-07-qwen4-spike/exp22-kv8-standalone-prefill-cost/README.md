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
(not run yet)
