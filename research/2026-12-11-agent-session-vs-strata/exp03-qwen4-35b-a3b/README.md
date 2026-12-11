# exp03 — Qwen4 35B-A3B: strata against lmk in the same agent session

## Purpose
The last comparison of the design `docs/design/2026-12-11-lmk-after-strata.md`: the one model both run, the one that
fits the smaller Macs. Its result is judged by the rule written there before this run.

## Arms (one after another, M3 Ultra 96 GB, one request at a time, thinking off on both)
| arm | engine | model files | settings |
|---|---|---|---|
| strata-q4 | strata, Metal component `strata-q4-lite` 0.1.77 (repo 7db50583b) | strata's "Ultra" build, 28.08 GB, setup's choice for this Mac | setup's config (`strata-qwen4-35b-a3b-ultra.json`: MTP auto, spec 2, pictures on, 131k context) with `effort: off`, `thinking: off` |
| lmk-q4 | lmk (this branch), mlx-engine fork | `qwen4-35b-a3b-4bit` (lmstudio-community MLX 4-bit) | the model page's recommended configuration: `thinking: false` |

The two builds are not the same weights at the same precision; each is what its tool installs for this Mac.
Thinking is off on both because it is lmk's recommended setting for this model and strata offers it (`--effort off`).

## Method
exp01's, unchanged: `tasks.py` (3 agent tasks × 5 rounds) then `session.py` (a 10-step code review with tools on lmk
main 19b20a7's files, steps 0–8, restart, steps 9–10). Each server is warmed with one short request.

## Expectations (written before the run)
Known: lmk on this model, this Mac: 1,424 tok/s reading a 4k prompt (about 1,350 at 31k), 70 tok/s decode
(docs/benchmarks.md). strata's speed on this model on a Mac: not known to me.

1. Tasks: both ≥ 14/15. 75%.
2. Step 0 wait (~10k new tokens): lmk 6–9 s. 70%. strata at least 20% shorter: 45%; within 20%: 35%; lmk at
   least 20% shorter: 20%.
3. Steps 1–8 wait, summed (~24k new tokens): same split as 2.
4. Time to the end of steps 1–8, summed: strata at least 20% shorter. 55% (its MTP drafting; lmk has no draft for
   this model on the recommended configuration).
5. The rule's outcome: lmk wins none of the four items. 50%.
6. Step 9 (after the restart): lmk under 8 s (restore ~1 s + ~5k new tokens); strata reads all ~40k again. 65%.

## Run
`./run.sh`
