# exp04 — where a draft round's time goes

## Purpose
exp02: Flash-Next's own MTP head is accepted 71% (prose) to 91% (code) of the time, and decode is still slower than
without it. The draft config's `block_size` is 2: each round drafts one token and verifies two (the bonus and the
draft). From exp02's numbers a round takes about 1.71 / 25.3 tok/s = 68 ms (prose) and 1.91 / 29.4 = 65 ms (code);
a plain step takes 1 / 30.4–31.6 = 32–33 ms (exp01 `off`). So a round costs about two plain steps and yields 1.7–1.9
tokens. Question: which part of the round costs the second step?

## Method
exp02's arm `on` (same split head, same config, `reset` shim), with `serve_timed.py`: wall-clock time of each phase
of `speculative_round`, the GPU synchronized before and after each phase so time is attributed, not overlapped:
- `draft`: the MTP head drafts one token (`_mtp_draft_block_active`).
- `verify`: the target's forward over 2 tokens, inside a cache transaction (`_verify_block`).
- `walk`: comparing draft and target tokens. `accept`: the head takes the verified states.
  `keep`: the target's caches roll back the rejected part. `draft_hidden`: the state for the next draft.
- `round`: the whole round. Means over all rounds, appended to `raw/timing-on.jsonl` every 200 rounds and at exit.
Probe only (exp01's 8 requests). The timed run is slower than exp02 because of the synchronization; the phases are
read as shares, and the round is compared with a plain step only roughly.
Conditions: M3 Ultra 96 GB, Flash-Next oQ4e, effort low, one request at a time.

## Expectations (written before the run)
1. Timed round mean between 60 and 80 ms: 70%.
2. `verify` is the largest phase: 75%. `verify` at least 48 ms (1.5× a plain step): 50%. (Reason: two tokens route to
   up to 20 distinct experts in each of 45 layers, and the one-token decode is bound by reading weights.)
3. `draft` (one MTP layer, one token) at most 8 ms: 55%.
4. `walk` + `accept` + `keep` + `draft_hidden` together at least 10 ms: 35%.

## Run
`./run.sh /private/tmp/claude-501/s/011534169002/scratchpad/fn-mtp-draft`
