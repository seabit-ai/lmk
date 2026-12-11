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
