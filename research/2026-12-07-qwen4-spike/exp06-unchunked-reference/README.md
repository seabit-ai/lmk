# exp06: is a 2,048 chunk already off? Qwen4 against an unchunked prefill

Date 2026-12-07. Same setup as exp05 (fork `c720f1e`, exp01's venv), Qwen4 only.

## Question

exp05 measured chunks 1,024 and 512 against 2,048 and found the first token's
distribution moving by 0.12 and 0.54 on a 6.8k-token prompt. 2,048 was the reference
only because it is upstream's default. The 6.8k prompt is still cut into four pieces at
2,048. The reference that means something is the prompt in one piece.

## Method

exp05's `probe.py`, unchanged, at chunks 8192, 4096 and 2048; `compare8192.py` is
exp05's `compare.py` with the reference changed from 2,048 to 8,192. The engine's log
line "Request prefill plan" says how the prompt was actually cut.

## Expectations (written before the run)

| # | What | Expected | Confidence |
|---|---|---|---|
| 1 | The engine honours 8,192 (one segment for the 6.8k prompt) | yes | medium — `validate_prefill_step_size` takes any positive integer; whether the plan or the 256-token checkpoint cadence cuts it anyway I have not read |
| 2 | 1.5k prompt: 2,048 vs 4,096 vs 8,192 | identical (TV 0.0000): none of them cuts a 1.5k prompt | high, if checkpoints do not cut |
| 3 | 6.8k prompt: 2,048 vs 8,192 | TV between 0.01 and 0.15 — the trend 512 → 1,024 → 2,048 says the error shrinks with the chunk but has no reason to be zero at 2,048 | medium-low |
| 4 | 6.8k prompt: 4,096 vs 8,192 | smaller than 3 | medium-low |

## Results (2026-12-07; `raw/compare.txt`)

| prompt | chunk | segments (engine log) | runner-up p | TV vs 8,192 |
|---|---|---|---|---|
| 1,465 | 8,192 / 4,096 / 2,048 | one | 0.0032 | 0.0000 |
| 6,765 | 8,192 | one | 0.0076 | — |
| 6,765 | 4,096 | two | 0.0076 | **0.0000** |
| 6,765 | 2,048 | four | 0.0012 | **0.0077** |

| # | Expected | Got |
|---|---|---|
| 1 | Engine honours 8,192 | yes |
| 2 | 1.5k prompt identical across the three | yes |
| 3 | 6.8k, 2,048 vs unchunked: 0.01–0.15 | **just under my range: 0.0077** |
| 4 | 6.8k, 4,096 vs unchunked: smaller than 3 | yes — zero to four decimals, though it cuts the prompt in two |

Together with exp05, on the 6.8k prompt, against one piece: 4,096 → 0.000,
2,048 → 0.008, 1,024 → about 0.12, 512 → about 0.54 (the last two were measured
against 2,048, not against one piece). The error is small at 2,048 and above and large
below it. One prompt, one position, one model build.
