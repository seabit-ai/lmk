# exp07 — building the forward vs running it, at 1 and 2 tokens

## Purpose
FMT-008: a 2-token forward costs about two 1-token forwards (62 vs 32–34 ms). FMT-009: weight bandwidth accounts for
about 4 ms of a step. Split each forward into the time Python takes to build it (the call returning lazy arrays,
plus any evaluation the model forces inside) and the time the GPU takes to run it, at 1 and 2 tokens.

## Method
`serve_build_run.py`: batch-invariant decode off (as exp05: both sizes take the same code). Two synchronizations per
forward: before the call, and after `mx.eval` of its outputs; the split point is the call's return. Counting starts
after a warm-up request (300 tokens) per arm. Arm `off`: no draft, 1-token forwards; arm `on`: the head, its
2-token verifies. One counted code request per arm, 400 tokens, temperature 0.
Conditions: M3 Ultra 96 GB, Flash-Next oQ4e, n-gram table on SSD, effort low, one request.

## Expectations (written before the run)
1. Total per forward close to uninstrumented (1 token 30–38 ms, 2 tokens 55–70 ms): 70%.
2. At 1 token, building takes at least half the forward: 40%. (The model has ~200 module calls and 4-stream
   hyper-connections per token; Python dispatch for a few thousand small ops is plausibly tens of ms.)
3. The part that grows from 1 to 2 tokens by more is running, not building: 55%.

## Run
`./run.sh /private/tmp/claude-501/s/011534169002/scratchpad/fn-mtp-draft`

## Result (2026-12-10, run 21:40–21:43; counted after a warm-up request)
| | forwards | build ms | run ms | total ms |
|---|---|---|---|---|
| 1 token (arm `off`) | 401 | 5.8 | 26.8 | 32.6 |
| 2 tokens (arm `on`, verifies) | 215 | 10.7 | 47.0 | 57.8 |
| ratio 2 / 1 | | 1.85× | 1.75× | 1.77× |

### Against the expectations
1. Totals close to uninstrumented: **held** (32.6; 57.8 against 62 in exp04).
2. Building at least half of a 1-token forward: **missed** (5.8 of 32.6 ms; running is 82%).
3. Running grows more than building in absolute terms: **held** (+20.2 against +4.9 ms).
Two things stand out. Building nearly doubles with one more token: the Python side of the forward does work per
token, which means some part of the forward loops over tokens. Running at 1 token (26.8 ms) is about 7× what reading
the weights would take (FMT-009), so the GPU time is not weight reads; and it grows 20 ms for the second token.
Where in the forward is the next question (exp08).
