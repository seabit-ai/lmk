# exp06 — which part of the forward doubles from 1 token to 2

## Purpose
FMT-008: a 1-token forward costs 32–34 ms, a 2-token verify 62 ms, on the same (ordinary) code path. Which modules
grow? A first estimate says the forward is not limited by reading weights: per token about 10 experts × 48 layers ×
3 × 2560 × 640 parameters at ~4.5 bits ≈ 1.3 GB, plus attention, shared experts and the head at 8 bits, roughly
3 GB in all; at the M3 Ultra's 819 GB/s that is about 4 ms, an eighth of a step. (Estimate from the config, not
measured.) So something other than weight bandwidth sets the step time, and the question is what grows with tokens.

## Method
`serve_modules.py`: the batch-invariant decode is off (as exp05), so 1-token steps and 2-token verifies take the
same ordinary forward. Each call of five module classes is timed, with the GPU synchronized before and after:
`ple_ngram` (the n-gram embedding layers, rows read from the table on SSD), `hyper_connection` (the 4-stream
gated residuals, two per layer), `linear_attention` (36 layers), `full_attention` (12 layers), `moe` (48 layers),
and the whole `forward`. Only target forwards of 1 or 2 tokens count. Arm `off`: no draft, 1-token forwards.
Arm `on`: the draft (exp02 setup), its 2-token verifies. One code request per arm, 400 tokens, temperature 0.
The synchronizations make every forward slower than in use; read the 1-vs-2 ratios and shares.
Conditions: M3 Ultra 96 GB, Flash-Next oQ4e, n-gram table on SSD, effort low, one request.

## Expectations (written before the run)
1. At 1 token, `moe` is the largest of the five: 50%.
2. The module with the largest absolute growth from 1 to 2 tokens: `moe` 45%, `ple_ngram` 20%, `linear_attention` 20%,
   other 15%.
3. `moe` time at 2 tokens at least 1.7× its time at 1 token: 55%.
4. The whole forward at 2 tokens at least 1.7× at 1 token, as without instrumentation: 70%.

## Run
`./run.sh /private/tmp/claude-501/s/011534169002/scratchpad/fn-mtp-draft`

## Result (2026-12-10, run 21:34–21:39) — not usable for the question
Raw: `raw/timing-*.jsonl`.
- Arm `off`, 402 one-token forwards: forward 341 ms, `moe` 254 ms of it. The server started right after the resident
  lmk stopped, with no warm-up request; a one-token forward without instrumentation is 32–34 ms (exp05). In arm `on`
  the two one-token forwards took 5,084 ms each (`moe` 4,612). Both are reading weights back into memory, not
  computing; the 1-vs-2 comparison is not possible from this run.
- Arm `on`, 215 two-token verifies: forward 134.5 ms against 62 ms without instrumentation (exp04): `hyper_connection`
  62.2 (97 calls), `moe` 26.4 (48), `linear_attention` 21.9 (36), `full_attention` 9.7 (12), `ple_ngram` 6.3 (1).
  About 200 synchronizations per forward more than double it, so shares here say more about calls than about work.
### Against the expectations
None can be read: (1)–(3) need a warm `off` arm; (4) the same. My design error: no warm-up, and a synchronization
around every module call. The follow-up, exp07, times each forward in two parts only and starts counting after a
warm-up request.
