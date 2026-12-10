# exp03 — Flash-Next 3-bit on a 96 GB Mac, n-gram table on SSD

## Purpose
Does a 90.8 GB build of Qwen3.8-Flash-Next (180B) load and answer on a 96 GB Mac once its n-gram table
(25.6 GB) stays on SSD, and what are its speeds and a first sign of its quality?

## Method
Machine: Apple M3 Ultra, 96 GB (GPU working set 77.76 GiB). Model:
`TensorFold/Qwen3.8-Flash-Next-MLX-3bit-MTP` @1d53b5c (3-bit, group size 32, affine, all tensors; its chat
template is byte-for-byte the Qwen3.8 27B's, so the prompt is built by code). One temporary lmk on port 1299:
thinking off, no draft model (the build's MTP head is not used), everything else lmk's defaults. **The resident
lmk is stopped for the run** and started again at the end.

As exp02: the weight files are copied with the file cache off and `residency.py` reports what share of the
table is in memory. **Changed before the run (2026-12-09):** this was written to go through a wrapper that
prepared the directory and patched lmk's fit check; lmk has the feature itself now (branch
`ngram-table-on-ssd`), so the server is plain `lmk serve` with `model.path` on the copy and `model.ngram_table`
left out — lmk is expected to put the table on SSD on its own, because 90.8 GB does not fit.

Measured: memory after load, after `lmk bench`, after the reads, after the tasks; `lmk bench`; read A and
read B of exp02's 34k-token conversation; five answers at temperature 0 (kept for reading, nothing to compare
them with); the three agent tasks of the listing gate, five rounds, at the model's default sampling
(`research/2026-12-07-qwen4-spike/exp12-listing-gate/tasks.py`).

## Expectations (written before the run)
1. lmk decides for SSD by itself and builds the directory: 85% (group size 32 is on mlx-vlm's own list). The server comes up and `lmk bench`'s
   answer matches the reference: 60% given that — nothing this size has gone through lmk, and I have not read
   how the engine's context fit treats a model that leaves 15 GiB.
2. `lmk holds` after load: 64–67 GB (file sizes: experts 61.7 GB + the rest 3.5 GB). 70% if it loads.
3. Decode: 15–35 tok/s. 50%. Reasoning: the listed Qwen4 35B-A3B does 69 tok/s; this model routes 10 of 512
   experts through 48 layers and is several times larger per token. Weak basis.
4. Cold read at 4k tokens (`lmk bench`, rows from SSD): 250–700 tok/s. 50%. Same weak basis.
5. Read A minus read B: 35–55 s (exp02: 42 s for the same tokens; the rows here are 136 bytes on the same
   16 KB pages). 60%.
6. Agent tasks: at least 13 of 15. 50%. No basis for a 3-bit build's quality beyond the model's size.
7. The context lmk offers is well under the model's 262,144: under 100,000. 60%.

## Baseline
None on this machine: the model has not run here. For scale: Qwen4 35B-A3B 4-bit, exp01 and exp02.

## Run
`./run.sh`
