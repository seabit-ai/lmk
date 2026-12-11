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
