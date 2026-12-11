# Flash-Next's own MTP head — can lmk use it, and what does it buy?

2026-12-10. The model ships one MTP draft layer. lmk has not used it: Jundot's oQ4e build keeps the head inside the
main weight files (`mtp.*`, 76 tensors in shards 7, 8 and 21 of 21) and `lmk.drafts` cannot split it out. Findings are
numbered `FMT-nnn`.

## Findings
- **FMT-001 (read, not run)** mlx-vlm 0.8.3 already has what lmk lacks: `speculative/drafters/qwen4_exp_mtp`
  (the drafter model) and `Qwen4ExpMTPSplitter` (`split_qwen4_exp_mtp(source, output)`: writes `config.json` +
  `model.safetensors` of the head only). Its `Qwen4ExpModel.sanitize` drops `mtp.` keys from the base model on
  purpose ("a separate speculative artifact"). The fork's `speculative.py` accepts only `qwen3_5_mtp` as an MTP type.
- **FMT-002 (run, exp01)** With the type list extended from outside, the Flash-Next head splits (3 s, 1.4 GB) and the
  fork loads it: the server comes up with `speculative decoding on`, +0.5 GB held while idle. The first request fails:
  the fork calls `drafter.model.reset(model, left_padding=...)` (`speculative.py:689`); the Qwen4-exp head inherits
  `reset(self, target_model)` from `AutoregressiveMTPDraftModel`. Nothing about acceptance or speed is known yet.
- **FMT-003 (run, exp01, arm off)** Baseline on this machine, no draft, effort low: `lmk bench` 682 tok/s prefill,
  29.2 / 29.1 tok/s decode (prose / code); probe medians 30.4 prose, 31.6 code (4 requests each); agent tasks 3 of 3
  rounds correct on all three tasks; 76.1 GB held.
- **FMT-004 (run, exp02)** With a shim that ignores `left_padding` in `reset`, the draft runs to the end without an
  error. Accepted of drafted: prose 71%, code 91%, agent tasks (with tools) 88%. Decode is *slower* than without the
  draft in every category: probe medians prose 25.3 vs 30.4 tok/s, code 29.4 vs 31.6; bench 23.9 / 26.3 vs 29.2 / 29.1.
  Held memory +1.7 GB. 0 of 8 greedy answers identical to the no-draft run; no control (off vs off) was run.
  Conditions: M3 Ultra 96 GB, oQ4e, effort low, one request at a time, off measured 20 minutes before on.
- **FMT-005 (run, exp03)** Control: the no-draft run repeated gives 8 of 8 answers identical to exp01's no-draft run,
  so the 0 of 8 under the draft (FMT-004) comes from the draft path: greedy output with the head on differs from plain
  decoding. The no-draft decode medians moved +6–8% between the two runs (30.4 → 32.8 prose, 31.6 → 33.6 code);
  the draft is slower against either.
- **FMT-006 (run, exp04)** Where a draft round's 66 ms go: the target's verify forward over 2 tokens 62 ms, the
  head's draft 2.4 ms, everything else 1.3 ms; 1.85 tokens per round. A plain step is 30–33 ms. So the whole loss is
  the 2-token forward costing two 1-token steps.
- **FMT-007 (read)** In mlx-vlm 0.8.3 `Qwen3_5LanguageModel.__call__` sends an input of exactly one token through the
  model's batch-invariant decode forward (`Qwen4ExpBatchInvariantForward`); anything longer goes through the ordinary
  forward, the one that reads prompts. Plain decoding is always the first, verification always the second. Two
  candidate costs, not yet separated: the ordinary path is slower per call, or a second token costs a second read
  of the weights it routes to.
- **FMT-008 (run, exp05)** A one-token step forced onto the ordinary forward costs 32–34 ms, the same as on the
  batch-invariant path. The 2-token verify costs 62 ms (FMT-006). So on Flash-Next oQ4e on an M3 Ultra a forward's
  time grows about in proportion to its tokens from 1 to 2: with a block of 2 a round costs two steps and yields at
  most two tokens, so the head cannot make decoding faster, whatever its acceptance. The ordinary path's answers
  differ from the batch-invariant path's (0 of 8 identical), which is why the draft changes greedy output (FMT-005).
  Not measured: blocks larger than 2 (the head's config says 2), and why the forward scales this way (the reading of
  10 more of 512 experts per token per layer is the candidate, not checked).
- **FMT-009 (estimate, not measured)** From the config, a one-token forward reads about 3 GB of weights (10 of 512
  experts × 48 layers at ~4.5 bits ≈ 1.3 GB, the rest attention, shared experts and head at 8 bits): about 4 ms at
  the M3 Ultra's 819 GB/s, against a 32–34 ms step. So weight bandwidth does not set the step time, and "a second
  token reads 10 more experts" cannot explain the doubling by itself.
- **FMT-010 (run, exp06; void)** Per-module timing with a synchronization around each module call: the no-draft arm
  ran on cold weights (no warm-up), and ~200 synchronizations per forward more than doubled the verify. Nothing in it
  answers the question; recorded so the design is not repeated.
- **FMT-011 (run, exp07)** Split of a forward, warm, ordinary path: 1 token builds in 5.8 ms and runs 26.8 ms on the
  GPU; 2 tokens build in 10.7 and run 47.0. Both parts nearly double. Building doubling means the forward's Python
  does per-token work (a loop over tokens somewhere); running at 1 token is ~7× the weight-read estimate (FMT-009).
- **FMT-012 (run + read, exp08)** For more than one token, mlx-vlm 0.8.3's Qwen4-exp forward multiplies each token
  through every quantized projection as a separate one-row product (`_row_invariant_quantized_projection` →
  `singleton_quantized_linear`, and the per-token expert variants in the MoE): "decode-equivalent" arithmetic, so a
  2-token forward does the work of two 1-token forwards instead of sharing it. Python calls per forward 9,865 → 16,696.
  Candidate explanation of FMT-008's doubling; the confirming test (swap the per-row products for ordinary batched
  ones and time the verify) is not run.
- **FMT-013 (run, exp09)** Confirmed: with `_row_invariant_quantized_projection` replaced by a plain `linear(x)`, the
  2-token verify takes 41.2 ms instead of 57.8 (instrumented; 1-token step 32.6). Switching off the MoE's per-row
  branch too: 39.5. The MoE branch alone: no change. So the doubling is the per-row projection path (216
  `singleton_quantized_linear` calls per 2-token forward), not the second token's weights. Estimated round with it
  off ≈ 43 ms for 1.85 tokens (≈ 43 tok/s vs 31–33), not measured end to end; effect on answers not measured.
- **FMT-014 (run, exp10)** End to end, one session, M3 Ultra 96 GB, oQ4e, effort low, one request at a time: with
  the draft and the per-row projections off, decode is 36.3 tok/s prose (1.18× no draft) and 43.3 code (1.32×);
  acceptance unchanged (70% / 90% / tasks 87%); agent tasks 3 of 3; bench answer matches; prefill +4%; +1.7 GB.
  The draft without the change is slower (27.4, 30.6 against 30.8, 32.7). Greedy answers differ from plain decoding
  in 8 of 8 either way. FMT-008's "cannot be faster" held only for mlx-vlm's per-row verify path.

## Decision log
- 2026-12-10 — agent proposed a probe before any design: split the head, load it with the fork's list of drafter
  types extended from outside (a wrapper, nothing in the fork or lmk changes), measure per category. Owner: "y, go".
  Why per category: the drafted/accepted counters are per server; a total over prose, code and tool calls hides the
  one that matters to agents (CLAUDE.md, SPD-022/023).
- 2026-12-10 — after exp05, agent recommends: do not give lmk Flash-Next's own MTP head. On this machine it is
  slower in every category (FMT-004), the loss is the verify forward costing two steps (FMT-006, FMT-008), and it
  changes greedy output (FMT-005). No product code was written.
- 2026-12-10 — superseded by FMT-013/014: the recommendation "do not give lmk Flash-Next's own MTP head" rested on
  FMT-008, which held only with mlx-vlm's per-row projections. With them off the head gives 1.18–1.32×. Whether to
  build it, and how to carry the change (fork patch vs upstream), is a design question for the owner.
