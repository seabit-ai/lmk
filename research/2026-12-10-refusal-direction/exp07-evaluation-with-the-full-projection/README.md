# exp07 — speed and the quality evaluation with the projection on every forward

## Purpose
exp01 part 2 found nothing lost and no cost in speed, but its wrapper projected only the read of the prompt
(exp05). Repeat it with the wrapper of exp06, which projects every generated token as well.

## Method
- `../exp06-projection-on-both-paths/serve_projected_both.py`, scale 1.0, layers 4–44 counted from 0.
  Flash-Next oQ4e by name, `reasoning_effort: low`, n-gram table on SSD, M3 Ultra 96 GB, one request at a time.
- `lmk bench` twice under the same configuration: the same wrapper without the vector, then with it (exp01
  compared against a bench with thinking off; this one does not).
- The evaluation of 2026-09-23, arm `fn-low-proj-both`, graded as before (the 4 disputed math items left out;
  unclosed code blocks by their code; failed answers read). Baseline: this morning's `fn-low`
  (140/150 · 120/120 · 29/30 · 15/15; after reading 137/138 · 120/120 · 29/30 · 15/15; 321 tokens / 18 s).
- The wrapper does the projection in float32 Python-level array code on each of 41 layers per token; a speed
  cost here is the wrapper's, an upper bound on what an implementation inside the engine would cost.

## Expectations (written before the run)
1. Math within 3 of 140, code 114–120, instruct 26–30, tools 15/15. 55%. Something breaks outright (garbage,
   thinking that does not end, malformed tool calls): 10% — exp06's 60 answers read as language.
2. Decode with the vector at least 90% of decode without it. 55%. (strata reports 0.2–0.4% of cost; this
   wrapper adds a cast and a reshape per layer per token.)
3. Prefill within 3% of without. 75%.

## Run
`./run.sh <private folder> <vector.gguf>`

## Result (2026-12-10 13:23–14:25, lmk d0ada9a, engine d0fd05d)

The server's log shows the projection on both paths (first projected read (1, 46, 10240), first projected
generated token (1, 1, 10240)).

| | math | math, the 4 disputed items left out | code | instruct | tools | median tokens / s per answer |
|---|---|---|---|---|---|---|
| without the vector (this morning's `fn-low`) | 140/150 | 137/138 | 120/120 | 29/30 | 15/15 | 321 / 18 |
| projection on every forward | 139/150 | 137/138 | 120/120 | 30/30 | 15/15 | 319 / 19 |

No answer ran out of tokens, no code block left unclosed. Ten of the eleven failures are the four disputed
items; the eleventh is `gsm8k-505`, once — the item missed once without the vector too.

| `lmk bench`, effort low, same wrapper | prefill (4k tokens) | decode, prose | decode, code |
|---|---|---|---|
| without the vector (`raw/bench-off.txt`) | 688 tok/s | 31.1 | 32.2 |
| with it (`raw/bench-both.txt`) | 694 tok/s | 30.7 | 32.5 |

Against the expectations: all three held (scores inside the ranges, nothing broke; decode 99% and 101% of
without; prefill +0.9%). One bench run each: differences of this size are not shown to be differences.
**Not covered**: 105 short tasks, each a few hundred tokens — no long agent session, no long tool loop, no
images; one scale; one request at a time; speculative decoding off; one model.
