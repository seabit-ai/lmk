# exp05 — why `TensorFold/Qwen3.8-Flash-Next-MLX-3bit-MTP` writes garbage here

A diagnosis, not an experiment: each check was run to rule one cause in or out, without a written expectation.
The numbers below were read off the terminal; the scripts are here to run again. Machine and versions:
M3 Ultra 96 GB, mlx 0.32.5, mlx-vlm 0.8.3 (the engine's pinned requirements), model @1d53b5c.

| check | script | result |
|---|---|---|
| the same garbage without lmk and without the engine (mlx-vlm's `load` + `generate`) | `direct.py` | yes: "We,irl(  given," for "What is the capital of France? One word." |
| rows read from SSD = the same rows dequantized from the weight file | `tablecheck.py` | identical (max difference 0.0) in shards 0, 1, 63, 127 |
| mlx's 3-bit dequantize, GPU against CPU against unpacking the bits by hand | `deq.py` | equal to bf16 rounding (6e-05 on values up to 0.04) |
| 3-bit `quantized_matmul` on the GPU against float matmul on the CPU: attention, shared expert, one routed expert, `lm_head` | `q3check.py` | within 0.8% (bf16) |
| 3-bit `gather_qmm` (what the routed experts use) at 64–512 tokens × 10 experts | `gqmm2.py` | within 1.2%; the 4-bit Qwen4 the same |
| tokenizer: transformers against the build's `tokenizer.json`; ids of the control markers | (inline) | identical |
| `config.json` against the official `Qwen/Qwen3.8-Flash-Next` | (inline) | same, but for the sampling defaults the build adds |
| tensor names, types and shapes against `mlx-community/Qwen3.8-Flash-Next-4bit` | `hdrdiff.py` | same layout; this build keeps the routers (`mlp.gate`) in BF16, has the MTP head, and quantizes `shared_expert_gate` at group 32 |
| **the table's rows replaced by zeros** | `ablate.py` | Flash-Next: still garbage ("\n\n"). Control, the listed Qwen4: "France's capital is Paris, …" — degraded, still an answer |

What follows: the garbage does not come from reading the table from SSD — the rows are bit-for-bit the file's,
and the model writes garbage without them too, where a working model of the same code still answers. It
comes from the rest of this build under mlx-vlm 0.8.3. Whether that is the build (uniform 3 bits everywhere;
its card reports generation only under another runtime, and for mlx-vlm only "construction, conversion and
strict weight loading") or mlx-vlm 0.8.3 on every Flash-Next, this machine cannot tell with this build: the
whole model in memory is 84.5 GiB, and the attempt ended in Metal's out-of-memory error.

One thing I got wrong on the way: a first version of the `gather_qmm` check showed a 100% difference at 512
tokens on the *working* Qwen4. The reference was at fault (one CPU matmul over 5,120 gathered experts), not
the kernel; `gqmm2.py` builds the reference 16 tokens at a time.

Next: a build made with mlx-vlm's own converter (exp06).
