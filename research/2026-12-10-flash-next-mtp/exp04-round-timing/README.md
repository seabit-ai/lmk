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

## Result (2026-12-10, run 20:54–20:59; 3,498 rounds over the 8 probe requests)
Probe speed with the timing on: prose median 24.7 tok/s (exp02: 25.3), code 30.2 (exp02: 29.4); acceptance identical
to exp02 (782 of 1,102; 2,179 of 2,396) — the synchronization barely slowed it.

| phase | mean ms per round |
|---|---|
| `draft` (head drafts 1 token) | 2.44 |
| **`verify` (target forward over 2 tokens)** | **62.1** |
| `walk` | 0.49 |
| `accept` | 0.36 |
| `keep` (roll back) | 0.33 |
| `draft_hidden` | 0.08 |
| **round** | **66.2** (1.85 tokens per round) |

A plain step without the draft: 1 / 30.4–33.6 tok/s = 30–33 ms (exp01, exp03). The verify forward over 2 tokens
costs about two plain steps; everything else in the round is 4 ms.

### Against the expectations
1. Round 60–80 ms: **held** (66.2).
2. `verify` largest: **held** (94% of the round). `verify` ≥ 48 ms: **held** (62.1).
3. `draft` ≤ 8 ms: **held** (2.4).
4. The rest ≥ 10 ms: **missed** (1.3 ms) — on the side of my overestimating the bookkeeping.
Not answered here: why a 2-token forward costs two 1-token steps. Read in the code (mlx-vlm 0.8.3,
`qwen3_5/language.py:1881`): a 1-token input takes the batch-invariant decode path, a 2-token input the ordinary
forward (the prompt-reading path). Whether the path or the second token's weight reads is the cost is exp05.
