# Qwen3.8-Flash-Next: what it is, and whether a Mac can hold it

2026-12-09. The owner asked about Flash-Next after looking at the 122B's numbers. Nothing was downloaded or run on
a Mac; this is what public repository data says, plus how a different engine serves the model on a GPU machine. Findings are numbered `FNX-nnn`.

## Findings

### FNX-001 — the model

`Qwen/Qwen3.8-Flash-Next` (HuggingFace API and its `config.json`, read 2026-12-09): 180.0B parameters, 360 GB in
BF16; mixture of experts, 512 experts with 10 used per token, 48 layers, hidden size 2,560; architecture
`qwen4_exp` — the implementation mlx-vlm shares with Qwen4 35B-A3B, which lmk lists; context 262,144; vocabulary
248,320 (the 27B's); image input; one MTP draft layer of its own. License tag `other`, terms not read. Its chat
template is not Qwen4's (different hash).

### FNX-002 — MLX builds, by size

More than 50 MLX repositories (HF search `Flash-Next`, filter `mlx`). Sizes are the repositories' file totals.

| repository | size | downloads | on a 96 GB Mac (GPU working set 77.76 GiB) |
|---|---|---|---|
| mlx-community/Qwen3.8-Flash-Next-4bit | 111.5 GB | 9.5k | does not fit |
| TensorFold/Qwen3.8-Flash-Next-MLX-4bit | 111.6 GB | 185k | does not fit |
| TensorFold/Qwen3.8-Flash-Next-MLX-3bit-MTP | 90.8 GB | 0.9k | does not fit |
| Sawfwair/Qwen3.8-Flash-Next-MLX-Mixed-2bit | 73.1 GB | 183k | weights fit, little left for conversations |
| TensorFold/Qwen3.8-Flash-Next-MLX-oQ2 | 67.7 GB | 0.3k | fits, about as tight as the 122B 4-bit (65 GiB) |
| pruned variants (99B-A5B 3-bit, REAP-288 oQ2h) | 37–59 GB | under 2k | fit; no longer the same model |

So on a 96 GB Mac only 2-bit-class builds are candidates. Not known: their quality (the most aggressive build lmk
lists, the 122B at 2–3-bit experts, was itself never put through the quality evaluation), speed, and whether the
engine fork loads them — same architecture family as Qwen4 is an inference, not a run.

### FNX-003 — an engine that tiers the experts can serve a build larger than its GPU memory

Seen on a machine outside this repo's scope (one 72 GB GPU, about 62 GB of RAM), serving a 3-bit GGUF build of this
model (83.6 GB) with the `strata` engine; read from that engine's own startup log. The details of that machine are
kept out of this repo (CLAUDE.md, rule 2); what matters here is the mechanism:

| part of the model | where that engine keeps it |
|---|---|
| the most-routed half of the 24,576 expert blocks (ranked by a precomputed routing-frequency profile) | GPU memory, computed on the GPU |
| the other expert blocks | page-locked RAM; computed on the CPU or swapped with the GPU set |
| dense weights, draft layer, vision tower | GPU memory |
| the n-gram embedding table (a third of the file size) | left on the SSD, rows read directly |
| KV cache: a fixed number of positions per layer | GPU memory; the rest in page-locked RAM |

Its log reports more than 90% of decode expert lookups served from GPU memory.

What this says about a Mac: mlx-engine has no such tiering. In unified memory the model fits whole or does not,
which is why only 2-bit-class builds are candidates on 96 GB (FNX-002).

## Decision log

- The owner, asked whether to try a 2-bit build on the 96 GB Mac: no (2026-12-09). Nothing further planned.
- 2026-12-10 — superseded in part: with the n-gram table left on SSD a 4-bit build does run on the 96 GB Mac
  and is listed (`qwen3.8-flash-next-oq4e`) — `research/2026-12-09-ngram-table-on-ssd/` NGT-007 to NGT-010.
  FNX-002's "only 2-bit-class builds are candidates" was true for loading the whole model.

