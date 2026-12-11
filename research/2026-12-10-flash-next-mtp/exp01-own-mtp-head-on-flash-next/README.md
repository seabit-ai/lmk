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

## Result (2026-12-10, run 20:23–20:35, Apple M3 Ultra 96 GB, Flash-Next oQ4e, thinking on / effort low, n-gram table on SSD)
Raw: `raw/`. The run stopped at the first request of arm `on`; every number below is from arm `off` except where said.

| | off | on |
|---|---|---|
| head split | – | 3 s, 1.4 GB (`config.json`, `model.safetensors`, tokenizer files) |
| server up with the draft | – | yes (`speculative decoding on (mtp, head from …)`) |
| `lmk bench` | answer matches; prefill 682 tok/s; decode 29.2 prose / 29.1 code | **exit 1**: every request failed with HTTP 500 |
| probe, prose (4 requests, 1,847 tokens) | median 30.4 tok/s (28.2–30.5) | – |
| probe, code (4 requests, 4,002 tokens) | median 31.6 tok/s (31.3–31.7) | – |
| agent tasks (3 rounds) | t1 3, t2 3, t3 3 | – |
| memory held | 76.1 GB (peak 77.3) | 76.6 GB (peak 77.6), idle, before any request |

Cause of the 500s (`raw/serve-on.log`): the fork's `speculative.py:689` calls
`self.drafter.model.reset(self.model, left_padding=...)`, and mlx-vlm's `AutoregressiveMTPDraftModel.reset`
(`drafters/mtp_base.py:57`, the base of the Qwen4-exp head) is `reset(self, target_model)` — it has no `left_padding`.
The fork's call was written for the Qwen3.5 head, whose `reset` takes it.

### Against the expectations
1. Head splits and loads: **held** (60%). The server came up with the draft.
2. Bench answer matches with the draft on: **not measured** — no request got through.
3. Acceptance: **not measured**. 4. Speed on vs off: **not measured**. 5. Identical answers: **not measured**.
6. Memory ≤ 3 GB above off: **held, idle only** (+0.5 GB, with no request run and no draft cache built).
What surprised: nothing in the load; the failure is one signature mismatch, found at the first round. It is the
first error and so the finding. Arm `off` numbers are a baseline for the next experiment, not a result about the draft.
