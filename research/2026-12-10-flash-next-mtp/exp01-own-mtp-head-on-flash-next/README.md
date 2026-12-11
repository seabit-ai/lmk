# exp01 — Flash-Next's own MTP head: does it load, how often is it right, what does it do to speed

## Purpose
The model ships one MTP draft layer; lmk has not used it (notes FMT-001). Before any design: split it out, load
it, and measure, per category, the three numbers a design would rest on — does it load at all, how many drafted
tokens the model accepts, what the decode speed becomes.

## Method
- Flash-Next, Jundot's oQ4e build @b1fed83, as `model.path` with `ngram_table: ssd`, `reasoning_effort: low`;
  M3 Ultra 96 GB; one request at a time; the resident lmk is stopped for the run.
- The head: mlx-vlm's `split_qwen4_exp_mtp(model dir, folder)`; lmk's `drafts.resolve` takes the folder as
  `model.draft_weights`. The fork lists only `qwen3_5_mtp`, so `serve_mtp.py` extends its list of MTP types
  from outside; the fork and lmk are not changed.
- Two arms in one session, same config except `speculative_decoding`: `off` and `on`.
- Per arm: `lmk bench`; `probe.py` — 4 prose and 4 code requests at temperature 0, tokens, decode tok/s
  (first streamed piece to the end), a hash of each answer, the draft counters read around each category;
  then exp12's agent tasks (with tools), 3 rounds, counters read around them.
- Numbers carry their conditions: thinking on at effort low, so the "prose" and "code" answers include the
  thinking; one request at a time; 4 requests per category.

## Expectations (written before the run)
1. The head splits and the fork loads it as a drafter, with the type list extended. 60%. (If not: the first
   error is the finding.)
2. With the draft on, `lmk bench`'s answer matches its reference. 75%.
3. Acceptance (accepted of drafted): prose at least 50%: 50%. Code higher than prose: 65%. The agent tasks
   within 10 points of prose: 55%.
4. Decode speed on against off, medians: code at least 1.2×: 35%. Prose at least 1.1×: 45%. Some category
   slower than without the draft: 30%. Reason for the low odds: only 10 of 512 experts run per token, and a
   verified block of several tokens touches more of them, so each round reads more of the weights.
5. The 8 greedy answers equal off and on in at least 6: 55%. (The verifier is an ordinary batched forward, not
   a one-token step; routing can differ in the last bit.)
6. Memory held with the draft at most 3 GB above without. 70%.

## Run
`./run.sh <folder outside this repo for the split draft>`
