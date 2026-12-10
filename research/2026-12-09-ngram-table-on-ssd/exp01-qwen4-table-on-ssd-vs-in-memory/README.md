# exp01 — Qwen4 35B-A3B 4-bit: the table on SSD against the table in memory

## Purpose
Does the table stay out of memory when the model directory is prepared, and what does it cost in speed and
in answers?

## Method
Machine: Apple M3 Ultra, 96 GB. Model: `lmstudio-community/Qwen4-35B-A3B-MLX-4bit` @6a3a6ed, thinking off, no
draft model, everything else lmk's defaults. Two temporary lmk servers on port 1299, one after the other, each
with its own empty prompt cache:

- `memory`: the model as downloaded.
- `ssd`: a directory made by mlx-vlm's `prepare_external_ple_model` (hard links, no copy, `cache_rows` 0).

Both run through `serve.py`, which adds group size 64 to mlx-vlm's list of table layouts in the process and
then starts `lmk serve` — no file under site-packages or the engine is edited.

Per arm: memory after load and after the long read (`lmk status`, `ps` RSS, `footprint`); `lmk bench` (cold
read of about 4k tokens, cache hit, decode); one cold conversation of about 30k tokens with tools (`probe.py
read`); five prompts at temperature 0, seed 1, 200 tokens each, one of them with tools (`probe.py answers`).

**Not controlled:** whether the weight files are in the operating system's file cache (no root, so no
`purge`). The `memory` arm reads every weight file just before the `ssd` arm starts, on a machine with tens of
GB unused, so the `ssd` arm most likely reads its rows from the file cache, not from the SSD. A Mac with little
free memory is the case this cannot show.

## Expectations (written before the run)
1. Adding group size 64 is enough: preparation succeeds and the server answers. 65%. (The reading code is
   written for any group size; what I have not checked is the row count / width checks against this build.)
2. `lmk holds` after load: `memory` about 30 GiB, `ssd` about 19–20 GiB (30 minus the 10.7 GiB table). 80% if
   1 holds.
3. Decode speed: within 5% of each other (16 rows per new token). 75%.
4. Cold read, 4k and 30k tokens: `ssd` slower, by 5–30%. 50% — the lookup leaves the GPU graph, goes through
   numpy once per 512-token block and dequantizes on the way back; I do not know how that weighs against the
   block's forward pass. Slower by more than 30%: 25%. No measurable difference: 25%.
5. Answers: the same text on at least 4 of the 5 prompts. 60% — same stored numbers, but dequantized by a
   different code path, and one differing last bit can flip a near-tie.

## Baseline
`docs/benchmarks.md`, same machine and model, 2026-12-07: cold 1,424 tok/s (4,044 tokens), decode 69.7 tok/s.

## Run
`./run.sh`
