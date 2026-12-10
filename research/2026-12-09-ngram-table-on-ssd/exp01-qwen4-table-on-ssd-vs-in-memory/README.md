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

## Result (2026-12-09, lmk 765fc86, engine d0fd05d)

| | table in memory | table on SSD |
|---|---|---|
| lmk holds, after load | 30.3 GB | 19.6 GB |
| lmk holds, after the 30k read | 31.6 GB | 20.9 GB |
| process RSS, after load → after the 30k read | 30.7 → 30.8 GiB | 19.9 → 25.3 GiB |
| `footprint`, after load → after the 30k read | 31 → 33 GB | 20 → 22 GB |
| cold read, 4,045 tokens (`lmk bench`) | 1,424 tok/s | 1,488 tok/s |
| cold read, 33,954 tokens with tools, plus 16 tokens written | 25.9 s | 25.6 s |
| decode, prose · code (`lmk bench`) | 69.1 · 68.7 tok/s | 68.8 · 68.8 tok/s |
| five answers at temperature 0 | — | all five the same text |
| context lmk offers | 1,033,216 | 1,048,576 |

Against the expectations:
1. Held. Adding group size 64 to the list was enough; the directory is 25 GB of hard links plus a manifest.
2. Held: 10.7 GB less.
3. Held.
4. **Failed, on the side I gave 25%**: no measurable difference in either read (one run each, so a few percent
   either way is not resolved). The lookup leaving the GPU graph costs nothing visible at this size.
5. Held, 5 of 5.

Not expected: the `ssd` arm's RSS grew 5.4 GiB during the 30k read while `lmk holds` grew 1.3 GB, the same as
in the `memory` arm. I did not look into what the extra RSS is made of.

What this run does not show, as the method said: the weight files were read in full by the `memory` arm two
minutes before, so the rows very likely came from the operating system's file cache. Reading them from the SSD
itself is exp02.

`probe.py read` crashed after its request finished (it divides by `ttftMs`, which is null for a request that
is not streamed), so `raw/result.txt` has no line for it; the two read times above are `totalMs` of that
request's `LmkChatDone` in `raw/serve-*.log`.
