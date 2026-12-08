# Qwen4-35B-A3B: no draft model, no 8-bit KV cache (2026-12-08)

0.8.0 listed Qwen4 without speculative decoding and at 16-bit KV, with "next version" on the backlog. The owner
said go on both (2026-12-08). Measured before building; the verdict is not to build. Evidence:
`research/2026-12-07-qwen4-spike/` exp19–22, findings Q4-030..032. Conditions of every number: M3 Ultra 96 GB,
one request, thinking off, lmstudio's 4-bit build, mlx-vlm 0.8.3's own generation loop (not our engine), one
prompt per kind, one run each.

## Decided (owner, 2026-12-08: "let our user know we don't do them and why")
- Qwen4 stays as listed: no draft, 16-bit KV on every Mac.
- The model page says so under Known issues, with the numbers; nothing is promised for a later version.

## Rejected, with reasons

**A. The model's own MTP head as the draft.** Code 66.2 → 80.4 tok/s (+21%), a tools-shaped rewrite 66.2 → 71.4
(+8%), prose 66.3 → 53.0 (−20%), at the model's own sampling; prose is slower at every block size and with a 4-bit
head too (exp20). The 27B's head is a gain on both kinds, so it is on by default there; here a default would
slow down half of what an agent writes. Cost of building: the head is a different kind of drafter from the
27B's (its own attention cache, prefilled from the target's hidden states for the whole prompt, equal acceptance
across a batch) — a new round in the engine, several hundred lines, and a restored cache has no hidden states
to prefill it from (exp19).
- Sub-option not taken: ship it as an opt-in for code-heavy agents. Not rejected on the numbers — rejected as
  "a setting that needs a paragraph to explain" until someone asks for it. The head is 1.72 GB and can be
  fetched alone (`exp19…/fetch_mtp.py`), so reopening is cheap on the weights side.

**B. RadixArk's DFlash 2 drafter.** Does not load: `is_causal: true`, and mlx-vlm 0.8.3 and main say "DFlash2
causal draft blocks are not currently supported" (exp21). Using it means porting the block from SGLang.
Reopen when mlx-vlm supports it — then it is the 27B's path and should be a small change.

**C. 8-bit KV.** 24.3 → 14.7 KB a token (−40%); prefill 1,464 → 635 tok/s at 125k tokens, −11% at 31k, none at 4k;
decode −14% at 125k; peak memory during the run higher (exp22). The cause is in mlx-vlm: its indexed
sparse-attention kernel takes float keys only. Our part (a batched quantized cache, disk records, the fit
formula) would sit on top of that slowdown. What it would buy — about 1.6× the window on a 48 GB Mac, computed,
not measured — is paid for with the thing this model is picked for. Reopen if mlx-vlm gets a sparse kernel for
quantized keys.

## Mine, corrected along the way
- I had written "next version: draft + 8-bit KV" into the backlog and the model page ("yet") before measuring
  either. Both lines are gone.
- Q4-007 said no DFlash drafter existed for Qwen4; one was published within days.
