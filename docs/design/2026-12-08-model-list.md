# The model list `lmk up` shows: newest on top, one line of why, the recommendation marked separately

2026-12-08, design dialogue with the owner. Revises `2026-12-07-first-run.md` §A (the list's order and columns);
§D (which model is recommended per memory size) stands. Nothing here is built.

## The problem
Owner, after a first run from Homebrew on a 64 GB Mac: "why is Qwen4 at the 8th position? Is Gemma 4 better than
Qwen4?! That ordering does not make sense at all."
The list puts the recommended model first and the rest by download size, smallest first. A reader takes a numbered
list for a ranking; this one ranks by file size. Qwen4 is 8th of 10 on a 96 GB Mac because it is 32 GB.

## Point 1 — order and what a row says — DECIDED
Owner, 2026-12-08: "agree."
- **Ordered by hand, not by size.** (I wrote "by how we would pick" here first; point 2b corrects that: the order
  is not the recommendation.)
- **Each row carries the model's one line of what it is** (`TestedModel.good_for`, already in the README's table).
- **The 27B's other bit widths (5, 6, 8) are folded into one line**: the same model in heavier files is not a
  choice a first-time user should be making among ten rows.

Rejected: recommended first, the rest by download size (what shipped in 0.8.0 / 0.8.1) — reads as a ranking and is not one.

## Point 2 — the actual order — DECIDED
Owner, 2026-12-08, as positions in my draft: "3,1,4,2,5,6", that is:

1. `qwen4-35b-a3b-4bit`
2. `qwen3.8-27b-4bit`
3. `qwen3.5-122b-a10b` (both builds)
4. `gemma-4-26b-a4b-4bit`
5. `gemma-4-31b-4bit`
6. `gemma-4-e4b-4bit`

then the folded line for the 27B at 5, 6 and 8 bits. A model that does not fit the Mac drops out of the list.

I recommended otherwise: the 27B first (the most tested), then Gemma 26B, then Qwen4 — on `lmk bench` Gemma 26B
reads (1,709 against 1,424 tok/s) and writes (119 against 70) faster than Qwen4 at half the size; Qwen4's one
measured advantage over it is the 1M context; the two were never run on the same quality tasks. The ruling puts the
Qwen family ahead of Gemma and Qwen4 ahead of everything. Consequence to carry: Qwen4's line in the list must not
say "fastest reader" (true only against the 27B).

## Point 2b — does "recommended" follow the order — DECIDED: no
Owner, 2026-12-08: "no need, order vs recommend are different things. Recent new hot model should be on top, but we
may not recommend them."
- **The order is by what is new and of interest**: the recent model people come looking for is on top.
- **The recommendation is a separate mark** on whichever row it is, and stays as `2026-12-07-first-run.md` §D has
  it (the 27B from 32 GB up; Gemma 26B on 24 GB; E4B on 16 GB). `lmk up` without a terminal keeps taking the
  recommended model, not the first row.

Rejected (mine): "recommended" = the first row, with Qwen4 first only from 64 GB up. My argument was that a
numbered list whose first row is not the recommended one argues with itself; the ruling is that the two say
different things and both are worth saying. Constraint this leaves for the wording: the top row must not read as
our pick — its line has to say what it is and that it is less tested.

## Point 3 — "minimum memory" in the list — DECIDED: no; say what it takes on this Mac
Owner, 2026-12-08: "agree."
- **No minimum-memory column**: the list already holds only what fits this Mac.
- **The size column is stated against this Mac**: `32 of 64 GB`, with a line saying the download is that big and
  the model takes about that much memory while it runs (Qwen4: 32.2 GB to download, 30.3 GiB loaded). One number
  for two questions: how long the download is, and what is left for everything else.

## Sketch (64 GB; wording to be settled when it is built)
```
 1  qwen4-35b-a3b-4bit       32 of 64 GB   430k context   new: 1M-token model, reads 4x faster than the 27B; less tested
 2  qwen3.8-27b-4bit         16 of 64 GB   262k context   the one we tested most                        recommended
 3  qwen3.5-122b-a10b-48gb   47 of 64 GB   262k context   the 122B for 64 GB Macs
 4  gemma-4-26b-a4b-4bit     16 of 64 GB   262k context   fastest here; MoE, 4B active
 5  gemma-4-31b-4bit         18 of 64 GB   262k context   Gemma at the 27B's size; slower, shorter context
 6  gemma-4-e4b-4bit          7 of 64 GB   131k context   the small one
    also: qwen3.8-27b at 5, 6 and 8 bits (19 / 23 / 30 GB) — the same model in heavier files
```

## Built (2026-12-08, branch `model-list`; owner: "y")
Settled while building — mine, none of it ruled, all of it easy to change:
- **A folded bit width is picked by typing its name** at the question (names were already accepted there); the
  line under the list says so. No second question, no extra flag.
- **Enter takes the recommended model**, whatever row it is on: the prompt reads `Which one? [2, the recommended one]`.
- **The row's line is `good_for` up to its first ";"** — no second text per model. Qwen4's now starts "the new
  Qwen4: reads 4x faster than the 27B, less tested" (the README's table shows the whole line).
- **"not downloaded" is no longer printed**; a row says `downloaded` / `partly downloaded` only when it is.
- **The header does not say "newest first"**: the order is the owner's, and for the rows below the second nobody
  checked release dates.
- **Both builds of the 122B are rows** where both fit (96 GB and up).

## Not decided here
Whether the README's Models table (grouped by "needs at least N GB") follows the same order.
