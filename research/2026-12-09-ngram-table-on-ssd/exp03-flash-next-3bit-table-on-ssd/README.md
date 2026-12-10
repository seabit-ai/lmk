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

## Result (2026-12-09, lmk d619dff, engine d0fd05d) — it loads and fits; what it writes is garbage

| | |
|---|---|
| lmk decided for SSD by itself | yes: "23.8 GB of the model stays on SSD (… automatic: the whole model does not fit this Mac)" |
| time to load | 35 s |
| lmk holds after load · after the two reads | 59.5 GB · 60.8 GB |
| context lmk offers | 262,144 (the model's maximum) |
| table bytes in memory after load · after read A · after read B | 0.0 · 9.91 · 9.47 GiB of 23.85 |
| read A (34,099 tokens, rows from the SSD) | 168.9 s |
| read B (same rows) | 52.6 s — about 650 tok/s |
| `lmk bench` | stopped at its first probe: the model's reply had no content |
| five answers at temperature 0 | none is an answer (`raw/answers.json`: fragments of words, stray `</think>`) |
| agent tasks | no tool call in 15 of 15; the script's "5 right" are the task whose right answer is *no* tool call, counted right for text that is not an answer |

Against the expectations:
1. First half held (lmk chose SSD, built the directory, the server came up). Second half **failed**: the
   answer does not match anything.
2. **Failed**, on the low side: 59.5 GB, expected 64–67. I added the non-table file sizes in GB and read them
   as if lmk printed GB; it prints GiB (65.2 GB = 60.7 GiB).
3, 4, 6: no data — the output is not text, so speeds and scores of it mean nothing.
5. Read A minus read B: 116 s, expected 35–55 s. **Failed.** More than twice the pages of exp02 came in
   (9.9 GiB against 5.6), and each second of a read B is slower here too; I did not separate the two.
7. **Failed**: lmk offered the full 262,144.

Before the run mlx-vlm's own manifest builder turned out not to find this build's table at all: it spells the
shards `shard_N`, the builder looks for `shards.N` (NGT-005). lmk writes the manifest itself since d619dff.

Why the output is garbage is exp05. It is not the table.
