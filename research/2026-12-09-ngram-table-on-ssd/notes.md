# The n-gram embedding table: can it stay on SSD? (NGT)

Question (owner, 2026-12-09): another engine runs Qwen3.8-Flash-Next by tiering its weights. On a Mac the only
tier that transfers is "leave it on SSD". The n-gram embedding table is a lookup table and about a third of the
weights (FNX notes; Qwen4 35B-A3B 4-bit: 11.5 GB of 32.1 GB). Tried here on the listed Qwen4 only.

## Findings

### NGT-001 — why the table is in memory today
Read in mlx-vlm as pinned (`mlx_vlm/models/qwen4_exp/ple_storage.py`, `qwen4_exp.py`, `utils.py`):

- A table stored as floats (BF16/F16/F32) is mapped from the weight file automatically at load.
- A **quantized** table "retains its existing loading path": it is loaded into memory like any other weight,
  unless the model directory was prepared beforehand (`prepare_external_ple_model`: a second directory of hard
  links to the weight files, an index without the table, a manifest of the table's byte ranges, and
  `text_config.ple_storage` in `config.json`). Nothing does that preparation on its own.
- `lmstudio-community/Qwen4-35B-A3B-MLX-4bit` has a quantized table (4-bit, group size 64). The preparation
  refuses it: `unsupported PLE quantization: {'bits': 4, 'group_size': 64, 'mode': 'affine'}` — its list of
  layouts has group size 32 only. The reading code itself takes the group size from the manifest.

So two things stand between the listed model and a table on SSD: nobody prepares the directory, and the
preparation does not accept this build's group size. Whether adding group size 64 to that list is enough is
what exp01 tries.

### NGT-002 — on Qwen4 it works, and costs nothing while the rows are in the file cache (exp01)
M3 Ultra 96 GB, Qwen4 35B-A3B 4-bit, thinking off, no draft model. With the directory prepared (and group size
64 added to mlx-vlm's list in the process), lmk holds 19.6 GB after load instead of 30.3 GB. Cold read 1,488
against 1,424 tok/s at 4k tokens and 25.6 against 25.9 s at 34k; decode 68.8 against 69.1 tok/s; five answers at
temperature 0 are the same text. One run each. The weight files were in the operating system's file cache.

### NGT-003 — the first time rows come from the SSD, a long read takes 2.7 times as long (exp02)
Same setup, weight files copied so that they had never been in the file cache (checked with `mincore`: 0.0% of
the table before the read). The 34k-token read took 68.0 s; the same rows again, 25.8 s. That is 1.25 ms a
token the first time. After the read 5.6 GiB of the table's 10.7 GiB sat in the file cache: rows are 144 bytes
but arrive as 16 KB pages. So the memory the table leaves is not all free on a machine that reads a lot — the
file cache takes part of it back, though the system can drop those pages when it needs to.
Not measured: a Mac with no room for that file cache; decode with cold rows; fetching rows in parallel.

### NGT-004 — a 32 GB Mac imitated by pinning 64 GB: no answer (exp04)
The machine swapped heavily before the first read finished and I stopped it. The imitation squeezes everything
else on the machine into the remainder too, so it shows nothing about a real 32 GB Mac. Nothing is claimed
for Qwen4 below the size where the whole model fits.

### NGT-005 — mlx-vlm's manifest builder does not find a table spelled `shard_N`
TensorFold's Flash-Next builds keep the official names (`…ngram_embedding.shard_7.weight`); mlx-vlm's loader
renames them, its manifest builder looks for `shards.7` only and reports "no PLE shards". lmk writes the
manifest itself and reads both spellings (`ngramtable._manifest`).

### NGT-006 — Flash-Next 3-bit (TensorFold) loads in 59.5 GB with the table on SSD, and writes garbage (exp03, exp05)
90.8 GB build on the 96 GB Mac: lmk chose SSD by itself, loaded in 35 s, held 59.5 GB, offered 262,144 tokens.
Nothing it wrote was an answer. The cause is not the table: rows from SSD equal the file's bit for bit, and
with the table zeroed it is garbage still, where the listed Qwen4 with a zeroed table still answers. Mlx's
3-bit kernels check out against CPU references. Open: the build, or mlx-vlm 0.8.3 on any Flash-Next.

### NGT-007 — Flash-Next at about 4.7 bits a weight runs on the 96 GB Mac (exp06)
`Jundot/Qwen3.8-Flash-Next-oQ4e-mtp`, 107.7 GB, table 32.0 GB left on SSD by lmk's own rule: lmk holds 70.6 GB,
offers 72,448 tokens, reads 658 tok/s at 4k tokens (354 at 34k), writes 30 tok/s, the three agent tasks 15 of
15 with thinking off. First read of a 34k-token conversation 190 s with its rows on the SSD, 96 s after.
This also settles NGT-006's open question: mlx-vlm 0.8.3 is fine on Flash-Next, the 3-bit build is not.

### NGT-008 — that build passes lmk's listing gate with its table on SSD (exp07)
`Jundot/Qwen3.8-Flash-Next-oQ4e-mtp` @b1fed83, M3 Ultra 96 GB, no draft model: the chat integration tests pass
with thinking off and on (12 passed, 3 skipped each: two need a draft, one needs a code renderer for the
template), the cache survives a restart, the three agent tasks are right 15 of 15 at xhigh and at low (and
with thinking off, exp06).

### NGT-009 — on the evaluation it is level with the 27B and slower (exp08)
Served by name, the model's own sampling, 3 runs an item, after reading the failed answers: at `low`
math 137/138 · code 120/120 · format 29/30 · tools 15/15, 18 s an answer; thinking off 137 · 120 · 26 · 15,
14 s. The 27B at low three days earlier: 138 · 120 · 30 · 15, 11 s. The evaluation is at its ceiling for both.

### NGT-010 — a conversation comes back from disk in about 3 s after a restart (exp09)
26,624 tokens restored in 2.5 s, 3,328 in 2.7 s; inside one life 3,328 tokens in 63 ms. `lmk bench`'s
"cached prefill" on this model was a continuation from memory, not a disk read (its 4033k tok/s is a clamp).

### What it would take to ship (read, not built)
- mlx-vlm's layout list lacks group size 64 (one line; ours to carry in a patch or to send upstream).
- Somebody has to prepare the directory: hard links + manifest + a changed `config.json`, 25 GB of links, a
  second or two. The preparation leaves out `tokenizer-compat/`, which Qwen4's tokenizer needs.
- The prepared directory's `config.json` differs from the downloaded one; lmk's cache identity and model id
  were not looked at for this.

### NGT-011 — on the 96 GB Mac, a cold read of Flash-Next is slow because of row page-ins, and the rows stay (exp10)
M3 Ultra 96 GB, Flash-Next oQ4e, table on SSD, 10k-token prompts that miss the prompt cache. New text: 255 and
331 tok/s (41.2 s and 30.6 s), with 351k and 250k page-ins. The same text again: 626 and 635 tok/s, with about 1k
page-ins, also after another new text was read in between. bench's probe: 598 tok/s. At most 31% of the 29.8 GiB
table was in memory, yet the rows a text needed stayed. Derived: about 70 µs per page-in, serial, and 33 page-ins per
token against 16 rows (weights, scales and biases are separate arrays). This is the case NGT-003 listed as not
measured. Not measured: fetching rows in parallel; a layout with each row's three parts together.

## Decision log
- 2026-12-09 — owner: "y, run it on Qwen4". Flash-Next is not touched; tiering the experts is not attempted.
- 2026-12-10 — owner, before going to bed: drive it to the finish line, onboard the feature for Qwen4 without
  asking, add Flash-Next to the supported list. The agent's reading: build and list on the branch; merge,
  push and tag stay with the owner.
- 2026-12-10 — agent: `qwen3.8-flash-next-oq4e` (Jundot's build) is listed, "needs at least 96 GB",
  recommended `reasoning_effort: low` (NGT-008, NGT-009). TensorFold's 3-bit build is not listed and gets no
  page of its own: one line under the listed model's Known issues says it writes nonsense (NGT-006).
  Rejected: a "tried, not listed" page for it — it is another build of a listed model, not another model.
- 2026-12-10 — agent: in `lmk up`'s list the new row goes third, under the two rows the owner put on top
  (design 2026-12-08-model-list says new goes on top; that order is the owner's, so it was not displaced —
  his to change).
- 2026-12-10 — owner, on the listed Qwen4 keeping its table in memory by default: "You should allow 32G to use
  it, and SSD by default." Done (design point 6); the agent's exception for Qwen4 is withdrawn. Still not run
  on a 32 GB Mac.
