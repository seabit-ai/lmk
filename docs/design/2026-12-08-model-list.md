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

## Point 3 — "minimum memory" in the list, and how to say what a model takes on this Mac — OPEN
Mine, not ruled: no minimum-memory column — the list already holds only what fits this Mac. What this user needs
is the context here (shown) and how much of this Mac's memory the model takes (today only the download size).
