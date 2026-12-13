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

## Result (2026-12-11, lmk b3ae033, strata 7db50583b with component 0.1.77)

Tasks: 15/15 on both. One run per arm. No step hit the 1,500-token cap.

| | strata-q4 | lmk-q4 |
|---|---|---|
| up | 47 s (after restart 11 s) | 21 s (after restart 6 s) |
| step 0 wait (~10k new) | 23.3 s (427 tok/s) | **7.4 s** (1,319 tok/s) |
| steps 1–8 wait, summed (~22k new) | 55.5 s (390–417 tok/s) | **23.8 s** (672–1,201 tok/s) |
| steps 1–8 time to end, summed | 62.3 s (716 tokens written) | **24.5 s** (244 tokens written) |
| step 9, after restart | 90.2 s (all 38,694 read again) | **5.6 s** (32,768 restored, 5,458 read) |
| step 10 | 12.4 s | 4.5 s |
| decode, steps long enough to time | 96–104 tok/s | 45 tok/s (one step; bench: 70) |

strata read prompts at a flat ~400–430 tok/s on every step, a third of lmk's rate and below its own rate on
Flash-Next (ASV-001, ~700). Why was not looked into. strata writes faster.

"Time to end" mixes in how much each model wrote: strata's build wrote a sentence of review before most tool calls
(716 tokens over steps 1–8), lmk's mostly called the tool directly (244). The two wait rows do not have that problem.

The design's rule (an item is won at ≥ 20% better): step 0 wait — lmk (68% shorter); steps 1–8 wait — lmk (57%);
time to end — lmk (61%, with the caveat above); tasks — tie. **lmk wins three of the four items.**

Against the expectations:
1. Held: 15/15 each.
2. lmk's 7.4 s is inside 6–9 s. The split: lmk ≥ 20% shorter, the case I gave 20%. I was wrong about strata: I
   carried over its Flash-Next prompt rate (~700) and expected more on a smaller model; it read ~420.
3. Same as 2: lmk ≥ 20% shorter.
4. Missed: lmk's time to end was shorter, mostly because strata wrote three times as much and read prompts 3× slower.
5. Missed: lmk won three items, not none.
6. Held: lmk 5.6 s; strata read all ~39k again (90 s).
