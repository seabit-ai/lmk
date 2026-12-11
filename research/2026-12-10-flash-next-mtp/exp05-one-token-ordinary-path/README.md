# exp05 — a one-token step on the ordinary forward

## Purpose
exp04: a draft round's verify forward over 2 tokens takes 62 ms, a plain step 30–33 ms. Plain steps go through the
batch-invariant decode forward, a 2-token verify through the ordinary forward (FMT-007). Separate the two causes:
is the ordinary forward slow, or does the second token cost a second step?

## Method
No draft. `serve_ordinary.py` makes `_supports_batch_invariant_decode` return False, so each one-token step takes
the ordinary forward. Everything else as exp03 (same config); probe only (8 requests). Compare with exp01/exp03 `off`
(30.4–32.8 prose, 31.6–33.6 code tok/s, i.e. 30–33 ms per token) and exp04's verify (62 ms for 2 tokens).
Conditions: M3 Ultra 96 GB, Flash-Next oQ4e, effort low, one request at a time.

## Expectations (written before the run)
1. Per-token time on the ordinary path (1 / decode median) at least 45 ms in both categories — i.e. the path is most
   of the cost: 45%. (Against: the batch-invariant path is meant for determinism, not speed; I have no reason to think
   the ordinary path is slower per token.)
2. At most 38 ms — i.e. the second token is the cost, and block-2 MTP cannot win on this model with this verify: 40%.
3. At least 6 of 8 answers identical to exp03: 30%.

## Run
`./run.sh`

## Result (2026-12-10, run 21:00–21:05)
| | exp01 / exp03 `off` (batch-invariant path) | exp05 (ordinary path, 1 token) | exp04 verify (ordinary path, 2 tokens) |
|---|---|---|---|
| prose decode median | 30.4 / 32.8 tok/s = 33 / 30 ms per token | 29.2 tok/s = 34 ms | 62 ms per forward |
| code decode median | 31.6 / 33.6 tok/s = 32 / 30 ms | 30.9 tok/s = 32 ms | (same) |
| answers identical to exp03 | 8 of 8 (exp01) | **0 of 8** | – |

Also seen, not explained: `lmk status` gave 99,072 tokens of context in this run (72,448 in the others) and held 74.6 GB
(76.1 GB in exp01/03). Nothing in lmk's config changed; the cause is not measured.

### Against the expectations
1. Ordinary path ≥ 45 ms per token: **missed** (32–34 ms).
2. ≤ 38 ms, so the second token is the cost: **held**. On this machine and model the forward's time grows about in
   proportion to its tokens from 1 to 2 (32–34 ms → 62 ms); the path is not what makes verification expensive.
3. ≥ 6 of 8 identical to exp03: **missed** (0 of 8). The two paths compute different numbers in the last bits, enough
   to change greedy text; this is also why the draft's answers differ from plain decoding (exp02, FMT-005).
