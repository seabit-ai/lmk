# What lmk does now that strata exists

2026-12-11. Status: **decided** (owner, "y, go"): freeze, one last comparison, the decision rule below written before
it is run.

## Facts (all M3 Ultra 96 GB, one request at a time)
- Flash-Next on strata against lmk: decode 70 against 37 tok/s; reading new prompt text about 700 against 155–630
  tok/s; agent tasks 15/15 on both (ASV-001, ASV-003, DSG-001).
- lmk's best model on this Mac (the 27B) against strata's Flash-Next: every wait in a 10-step agent session is
  longer on lmk, 89 s against 36 s for steps 1–8 (ASV-001).
- lmk's decode gap is below lmk, in mlx-vlm and MLX: the GPU part of a token alone is longer than strata's whole
  token (DSG-004). Closing it means writing kernels, i.e. building strata.
- lmk's cold prompt reads on Flash-Next are row page-ins (NGT-011); a fix could bring 41 s to near 17 s, still behind
  strata's 13 s.
- After a restart in the middle of one agent session lmk wins: 22–29 s against 52 s, also with strata's
  `--conversation-spill-persist` (ASV-002, ASV-005). A resident service seldom restarts.
- strata is a full product (MIT, desktop app, coding-tool integrations), and by its own documentation also runs
  Qwen4 35B-A3B on a Mac with 16 GB. Of lmk's tested models it does not list the dense Qwen3.8 27B and Qwen3.5 122B.

lmk's own yardstick (CLAUDE.md): who wrote the engine does not matter, what the user feels decides.

## Decision
1. **Freeze** engine and speed work on lmk: own-mtp (Flash-Next's own MTP head), cold-read prefetch, decode-step
   work. Branches `own-mtp`, `decode-gap`, `cold-read` stay unmerged and are not deleted.
2. **One last comparison**: Qwen4 35B-A3B, strata against lmk, the same agent session as ASV exp01 (tasks + 10 steps
   + a restart), on this Mac. It is the model both run and the one that fits the smaller Macs, where most users are.
3. **The rule, written before the run.** An item is won when one side's number is at least 20% better.
   Items: step 0 wait; steps 1–8 wait, summed; time to the end of steps 1–8, summed; tasks (score).
   - lmk wins none of them: lmk stops as a product. What it learned (model pages, known issues, measurements) is
     written up in public or offered to strata.
   - lmk wins at least one: lmk narrows to what it wins, and points Flash-Next users to strata.
   - The restart step is reported, but on its own it does not keep lmk (a resident service seldom restarts).

## Outcome (2026-12-11, ASV exp03)
Qwen4 35B-A3B on this Mac, thinking off: lmk won step 0 wait (7.4 s against 23.3 s), steps 1–8 wait (23.8 s against
55.5 s) and time to end (24.5 s against 62.3 s, partly because strata's build wrote more); tasks tied 15/15
(ASV-006). By the rule: **lmk narrows to what it wins, and points Flash-Next users to strata.** What "narrows"
means in the product is the next design point.

### What "narrows" means (owner, 2026-12-12: "both", to this proposal)
- README's model table drops Flash-Next. Its model page stays and says, with the numbers, that strata runs it faster
  on this Mac (ASV-001).
- lmk lists Qwen4 35B-A3B (where it is faster than strata, ASV-006) and the models strata does not run: Qwen3.8 27B
  and Qwen3.5 122B.
- A ruling, not a go: the README and model-page changes wait for an explicit go.

### Flash-Next: out of the table, not last in it (owner, 2026-12-12: "agree")
- Flash-Next leaves both README's model table and the `lmk up --choose` list. Its model page stays; a config with
  `name: qwen3.8-flash-next-oq4e` still loads, so nobody already on it breaks.
- The page states both sides, with conditions (M3 Ultra 96 GB, one request at a time): strata reads prompts faster on
  Flash-Next (ASV-001). On 35B-A3B the reverse holds for reading (~420 against 670–1,320 tok/s, ASV-006) while strata
  writes about twice as fast (96–104 against 45–70 tok/s), so lmk's win is the agent shape — much read, little written.
- Rejected: **move it to the end of the table.** The table answers "which should I install"; a row that says "works, but
  another tool is faster" makes the reader do that sorting themselves.

## Rejected
- **Keep closing the speed gap inside lmk** (parallel row prefetch, fewer per-layer evals, Flash-Next's own MTP
  head): each piece is measured or estimated well short of strata, and the decode gap is in MLX's per-token cost.
- **lmk drives strata as Flash-Next's engine** (ASV option 2): strata already ships its own server, setup and app;
  lmk's layer on top would duplicate it, and tie lmk to another project's releases. Not ruled out for good: revisit
  only if the comparison leaves lmk a reason to exist.
- **Give lmk up now, without the comparison**: the one model both run on small Macs is unmeasured.
