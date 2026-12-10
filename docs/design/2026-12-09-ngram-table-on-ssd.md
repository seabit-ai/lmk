# The n-gram table can stay on SSD

Status: **built on branch `ngram-table-on-ssd`, not merged.** The owner asked for it on 2026-12-09 ("drive this
direction all the way to its finish line … no need to ask for my permission to onboard this feature to qw4,
and also let's add flash-next to our supports list") and was away while it was built, so the points below were
decided by the agent alone. Each is marked **decided by the agent**; any of them is the owner's to overturn.

Evidence: `research/2026-12-09-ngram-table-on-ssd/` (NGT-001…).

## What it is for
Qwen4-family models (Qwen4 35B-A3B, Qwen3.8-Flash-Next) carry an n-gram embedding table: a third of the
weights, of which a token reads sixteen rows. Left on SSD, the listed Qwen4 holds 19.6 GB instead of 30.3 GB
with the same speeds and the same answers (NGT-002), and a 91 GB build of Flash-Next fits a 96 GB Mac at all.
The price: the first time a row is needed it comes from the SSD — a 34k-token read took 68 s instead of 26 s,
once (NGT-003).

## Points

### 1. Who decides where the table goes — decided by the agent
**In memory when the whole model fits this Mac, on SSD when only the rest does.** The comparison is the fit
check lmk already has (weights + 3 GiB against what macOS gives the GPU), so every model that loaded before
loads exactly as before, and the only new behaviour is that some models that were refused now start.
`model.ngram_table: ssd | memory` overrides it; `auto` or nothing is the rule above. `lmk status` says on its
memory line how much of the model stays on SSD and whether that was automatic or set.

(Withdrawn for Qwen4 by the owner on 2026-12-10, point 6.) One exception, for honesty about what was measured: **a tested model is left to choose only if its page lists
it with the table on SSD.** The listed Qwen4 was accepted with the table on SSD on one 96 GB Mac, where the
whole model fits anyway; what it does on a Mac where it does not fit (32 GB) is unknown — the one attempt to
imitate that gave no answer (NGT-004). So for `qwen4-35b-a3b-4bit` an unset `ngram_table` means `memory`,
exactly as before this feature, and `ngram_table: ssd` is the user's explicit choice. A model given by
`model.repo` / `model.path` is untested by definition and gets the plain rule.

Revised 2026-12-10, with the first model listed that way (`qwen3.8-flash-next-oq4e`, 107.7 GB, table 32 GB):
**for a tested model the line is the one the README's table uses — on SSD where loading the whole model would
leave less than a useful context (32,768 tokens), by the engine's formula with the model's measured figures.**
The plain rule gets a 128 GB Mac wrong for this model: the whole of it passes the fit check there with about
a gigabyte to spare, lmk would load all of it and offer a context of a few thousand tokens, while the README
says 128 GB runs it at full context. One function (`models.table_on_ssd`) now answers for the README, for
`lmk up`'s list and for the config. `lmk status` says "automatic for a 96 GB Mac". Only 96 GB is measured.

Rejected:
- *The plain fit rule for tested models too.* See the 128 GB case above: it loads and is useless.
- *Listing Qwen4 as "needs at least 32 GB"* because the formula says 77k tokens fit there with the table on
  SSD. The formula knows nothing about the file cache the rows then depend on.
- *Always on SSD.* Costs every user of the listed Qwen4 the slow first read to free memory most of them do
  not need (on 96 GB the context goes from 1,033,216 to 1,048,576).
- *On SSD whenever it buys more context.* A second threshold to explain; the rule above is one sentence.
- *No config key.* The acceptance of the listed Qwen4 needs to force `ssd` on a Mac where the model fits, and
  so does anyone who wants the memory back for something else. One key, three values, in the style of
  `kv_cache_bits`.

### 2. Where the prepared directory lives — decided by the agent
mlx-vlm reads a quantized table from SSD only out of a directory prepared for it (NGT-001). lmk builds that
directory at every start under `~/.lmk/model-view/`: symbolic links to the model's files, its own
`config.json` and index, and the manifest of the table's byte ranges. It costs reading file headers. The
downloaded model is not touched and stays usable by every other tool.

Rejected:
- *Prepare at `lmk pull`.* A second artifact that can go stale against the config and the download; building
  it at start has nothing to keep in step.
- *mlx-vlm's own `prepare_external_ple_model`.* Hard links (same volume only), and it leaves out
  `tokenizer-compat/`, which Qwen4's tokenizer reads.
- *Loading the table lazily inside the engine fork.* More code in the fork for what a directory of links does.

### 3. Group size 64 — decided by the agent
mlx-vlm's list of table layouts it will read from disk has group size 32 only; the listed Qwen4 is group size
64. Its reading code takes the group size from the manifest and reads 64 correctly (exp01: five of five
answers identical to the in-memory table). lmk adds the entries to that list in its own process
(`ngramtable.allow_group_size_64`). Owed: the one-line change upstream, after which this goes.

Rejected: patching site-packages at install (invisible, breaks on reinstall); carrying it in the engine fork
(the list is mlx-vlm's, not the engine's).

### 4. The prompt cache — decided by the agent
The cache identity does not change with where the table is: the answers are the same, so records written
with the table in memory are hits with it on SSD and the other way round. The engine is handed the view to
load from; identity, sampling defaults and everything else still read the model's own directory.

### 5. Not done — decided by the agent
- *Fetching rows ahead or in parallel*, which would shorten the slow first read. Not built: complexity before
  anyone has asked. The cost is on the model pages as a known issue with its number.
- *Tiering the experts* (what makes a 4-bit Flash-Next fit elsewhere). mlx-vlm keeps a layer's 512 experts in
  one array; this would be the largest change the engine fork has seen.
- *A model given by `model.repo`* is still judged by its whole download before downloading: lmk cannot know
  the table's size until the files are here. After the download the rule in point 1 applies to it too.

### 6. Qwen4 on a 32 GB Mac — decided by the owner, 2026-12-10
"You should allow 32G to use it, and SSD by default." The exception in point 1 for the listed Qwen4 is
withdrawn: it is listed with its table (`ngram_table_gb`), so on a Mac where the whole model leaves no useful
context — 32 GB — lmk leaves the table on SSD by itself, and the README lists the model from 32 GB (77k of
context by the formula). Where the whole fits (48 GB and up) nothing changes: table in memory.
The agent had recommended keeping 48 GB as the floor until a 32 GB Mac had run it (NGT-004: the one
simulation gave no answer). That is now a constraint on the page, not on the product: the page says in bold
that no 32 GB Mac was run and that reading may be slower there.
The agent's reading of "SSD by default": by default on the Macs where the whole model does not fit, not on
every Mac (point 1's rejected "always on SSD" stands: on 48 GB and up it would cost the slow first read for
memory most do not need). The owner's to correct.

### 7. The choice is written into config.yaml — decided by the owner, 2026-12-10
"IMO you should write those details into config. so it's visible" · "y, write the result with the reason, go".
When a tested model with such a table is chosen (`lmk up` the first time, `lmk up --choose`), lmk writes
`ngram_table: ssd` or `ngram_table: memory` under its name — the result for this Mac, not `auto` — with the
reason as the line's comment (sizes of the whole model and of the table, this Mac's size, what the other value
does). Choosing another model replaces the line; a model without the table gets none.
A config without the line (older files, hand-written ones, `model.repo` / `model.path`) still gets the rule of
points 1 and 6 at start, and `lmk status` says it was automatic.
Not done here: `kv_cache_bits` is still written as `auto` (the agent raised it; a separate question).
Rejected: writing `ngram_table: auto` — visible key, invisible decision.

## Outcome (2026-12-10)
- Qwen4 35B-A3B: listed from 32 GB, table on SSD by itself there and in memory from 48 GB (point 6); its page has the measurements.
- Flash-Next: `qwen3.8-flash-next-oq4e` is listed with its table on SSD by itself on 96 and 128 GB Macs
  (research NGT-007 to NGT-010). In `lmk up`'s list its size column is what it holds in memory (76 GB), with
  the download (108 GB) as a note — decided by the agent: "108 of 96 GB" reads as an error.
- Owed: see `docs/backlog.md`.

