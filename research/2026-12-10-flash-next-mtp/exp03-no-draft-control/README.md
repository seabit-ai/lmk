# exp03 — control: the no-draft arm of exp01, run again

## Purpose
exp02 found 0 of 8 greedy answers identical between the no-draft run (exp01) and the draft run, and a slowdown of 7–17%.
Neither is readable without a control: do two no-draft runs agree with each other, and is the speed baseline stable?

## Method
exp01's arm `off` exactly — same config, same wrapper (`../exp01-own-mtp-head-on-flash-next/serve_mtp.py`, which changes
nothing for a server without a draft), same bench, same probe, same 3 task rounds — run once more, about 80 minutes
later, same machine. Compare answer hashes and decode medians with exp01 `off`.

## Expectations (written before the run)
1. At least 6 of 8 probe answers identical to exp01 `off` (same sha): 60%. (Greedy decoding on one machine should repeat;
   MoE routing and batched kernels may still differ in the last bit.)
2. Decode medians within 5% of exp01 `off` (prose 30.4, code 31.6 tok/s): 70%. So the draft's 0.83× / 0.93× would be real.
3. Agent tasks 3 of 3 correct on all three: 85%.
If 1 fails (fewer than 6 identical), exp02's 0 of 8 says nothing about the draft.

## Run
`./run.sh`

## Result (2026-12-10, run 20:48–20:53; same machine and config as exp01 `off`)
| | exp01 `off` | exp03 `off` (this run) |
|---|---|---|
| probe answers identical to exp01 `off` | – | **8 of 8** (token counts equal in 8 of 8) |
| probe prose, decode median (min–max) | 30.4 (28.2–30.5) | 32.8 (31.1–33.0) |
| probe code, decode median (min–max) | 31.6 (31.3–31.7) | 33.6 (32.7–33.8) |
| `lmk bench` decode prose / code | 29.2 / 29.1 | 31.6 / 33.7 |
| agent tasks, 3 rounds | 3 / 3 / 3 | 3 / 3 / 3 |
| memory held | 76.1 GB | 76.1 GB |

### Against the expectations
1. ≥6 of 8 identical: **held** (8 of 8). So exp02's 0 of 8 is the draft's doing: with the draft on, greedy output
   is not the output of plain decoding. Why (which computation differs between the verify pass and the plain step)
   is not measured.
2. Decode medians within 5%: **missed** — +8% prose, +6% code, the same way in bench (+8%, +16%). The baseline
   drifts by that much between two runs 25 minutes apart; cause not measured. Against either baseline the draft is
   slower (prose 0.77–0.83×, code 0.88–0.93×).
3. Tasks 3 of 3: **held**.
