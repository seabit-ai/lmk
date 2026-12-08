# The model list `lmk up` shows: ordered by what we would pick, one line of why

2026-12-08, design dialogue with the owner. Revises `2026-12-07-first-run.md` §A (the list's order and columns);
§D (which model is recommended per memory size) stands. Nothing here is built.

## The problem
Owner, after a first run from Homebrew on a 64 GB Mac: "why is Qwen4 at the 8th position? Is Gemma 4 better than
Qwen4?! That ordering does not make sense at all."
The list puts the recommended model first and the rest by download size, smallest first. A reader takes a numbered
list for a ranking; this one ranks by file size. Qwen4 is 8th of 10 on a 96 GB Mac because it is 32 GB.

## Point 1 — order and what a row says — DECIDED
Owner, 2026-12-08: "agree."
- **Ordered by how we would pick** on this Mac, not by size.
- **Each row carries the model's one line of what it is** (`TestedModel.good_for`, already in the README's table).
- **The 27B's other bit widths (5, 6, 8) are folded into one line**: the same model in heavier files is not a
  choice a first-time user should be making among ten rows.

Rejected: recommended first, the rest by download size (what shipped in 0.8.0 / 0.8.1) — reads as a ranking and is not one.

## Point 2 — the actual order — OPEN

## Point 3 — "minimum memory" in the list, and how to say what a model takes on this Mac — OPEN
Mine, not ruled: no minimum-memory column — the list already holds only what fits this Mac. What this user needs
is the context here (shown) and how much of this Mac's memory the model takes (today only the download size).
