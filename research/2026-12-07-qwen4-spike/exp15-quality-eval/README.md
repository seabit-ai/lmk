# exp15 — how good are Qwen4-35B-A3B's answers, by effort level, next to the 27B

## 目的
The page recommends the model's default effort (`high`) for want of evidence, and says nothing about quality
against the 27B. Run the evaluation that chose the 27B's setting.

## 方法
The harness and data of `research/2026-09-23-intelligence-27b-vs-122b` unchanged (`harness/run.py`, results into
this folder through `EVAL_RAW_DIR`): math — 50 GSM8K problems; code — 40 HumanEval problems, the model's function
run against the task's tests; instruct — 10 format constraints checked by program; tools — 5 multi-step tool tasks
on an in-memory file system. Every item 3 times, the model's own sampling (temp 1.0, top_p 0.95, top_k 20),
max_tokens 8000, a run that ends on the token limit counts as wrong and is counted separately, two requests at a
time. One temporary lmk per arm on port 1236, branch `qwen4-wiring`, engine 19005d2, KV 16-bit, no draft.
Apple M3 Ultra 96 GB, resident lmk (27B) up and idle.

Arms, in this order: `q4-off` (`thinking: false`), `q4-low`, `q4-high` (the default), `q4-xhigh`, then `27b-low`
(qwen3.8-27b-4bit, `reasoning_effort: low`) as a same-day control on today's engine.

## 对比基准
2026-09-23, engine of that day: 27B-low math 141/150, code 119/120, instruct 30/30, tools 15/15, 0 over the limit,
median 337 tokens / 12 s. 27B-off 143 / 115 / 23 / 15. 27B-xhigh 136 / 107 / 29 / 15, 20 over the limit.

## 预期（跑之前写）
1. The 27B-low control lands within 3 items of its September row in each category (70%); if not, the engine move
   changed something and the September rows are not a baseline.
2. Qwen4 math: every arm 135–147 of 150 (65%). Code: 105–118 of 120, below the 27B-low's 119 (55% — 3B active
   parameters). I hold both loosely: nobody here has seen this model work on anything harder than a file read.
3. instruct: thinking arms 27+ of 30, off lower (60%, the 27B's pattern).
4. tools: 15/15 in every arm (75%).
5. xhigh runs into the 8000-token limit on some items, the other arms on none (60%).
6. Median seconds per item well under the 27B's 9–13 s in every arm (85%).
No guess at which Qwen4 level wins.

## 结果
One run, 2026-12-07 15:13–16:38, lmk 4bc7b20, engine 19005d2. `grade.txt`, `raw/<arm>/`, `progress-<arm>.txt`.

**Changed during the run**: `q4-high` and `q4-xhigh` were skipped on the owner's word ("your test is not very hard …
probably don't need to spend too much time on other thinking levels"). Three arms ran.

**As the harness graded it**

| arm | math | code | instruct | tools | over the token limit | median tokens / s per answer |
|---|---|---|---|---|---|---|
| 27b-low | 141/150 | 120/120 | 30/30 | 15/15 | 0 | 332 / 11 |
| q4-off | 141/150 | 113/120 | 25/30 | 15/15 | 1 | 157 / 5 |
| q4-low | 141/150 | 95/120 | 23/30 | 15/15 | 2 | 208 / 6 |

**After reading every failed answer** (owner: "are those fails true fails? not your problem is wrong?")

Two things in the grading were not the models' fault.

1. Four of the 50 math items have a reference answer a careful reader can dispute; all three arms lose on them
   together. `gsm8k-12` (lemon tree: 90 ÷ 7.5 = 12 years to break even, reference 13 "before he starts earning");
   `gsm8k-675` (dog toys: the wording does not fix the count, reference 33); `gsm8k-1288` (no unit asked: 2040
   minutes or 34 hours, reference 34); `gsm8k-306` (bakery: "half of what is left is sold equally in the afternoon
   and evening" — 5 by the literal reading, reference 10). I sampled these from GSM8K in September by seed and did
   not check the references then; the September rows carry the same four.
2. In `q4-low`, 16 code answers open a ```` ```python ```` block and end without closing it. The harness wants a
   closed block, found none, and ran the whole reply as code. `regrade_code.py` runs the unclosed block's code
   against the same tests: all 16 pass. Token counts say the model stopped there itself (nothing was dropped on
   the way to the client). Not seen once in `q4-off` or `27b-low`.

| arm | math, the 4 disputed items left out | code, by whether the code passes | instruct | tools |
|---|---|---|---|---|
| 27b-low | 138/138 | 120/120 | 30/30 | 15/15 |
| q4-off | 137/138 | 113/120 | 25/30 | 15/15 |
| q4-low | 137/138 | 111/120 (16 of them in an unclosed block) | 23/30 | 15/15 |

What is left are real misses. Math: 1 pm to 6 pm counted as six hours (once per Qwen4 arm). Code, q4-off:
`HumanEval-132` three times (the 27B got it three times), `rounded_avg` without the `0b`, an empty string not
handled, two more. Code, q4-low: 7 wrong and 2 that thought to the 8000-token limit. Instruct: "no letter e" 0 of 6
across the Qwen4 arms, "exactly five words" 3 misses, and in q4-low "ALL CAPITALS" 3 of 3 — it writes one word in
mixed case, then says "let me fix that" and repeats the sentence.

**Against the expectations**
1. The control held: 27b-low is within 3 items of September in every category (141/119→120/30/15).
2. Math: all arms in 135–147 as graded — held. Code: q4-off 113 inside my 105–118, q4-low 95 below it as graded
   (111 by the code), both below the 27B — held.
3. "Thinking arms 27+, off lower" — wrong both ways: q4-low 23, q4-off 25.
4. tools 15/15 everywhere — held (and so useless for telling them apart).
5. xhigh not run. q4-low and q4-off both hit the limit (2 and 1); I had said the others would not.
6. Median 5–6 s against the 27B's 11 s — held.

**What it supports**: on these four small categories the 27B at `low` is at least as good as Qwen4-35B-A3B at
either setting and better on code (120 against 111–113 of 120) and format (30 against 23–25 of 30), at twice the
time per answer. For Qwen4, thinking off is no worse than `low` anywhere and keeps its code blocks closed.
**What it does not**: `high` and `xhigh` were not run; 3 runs per item; the hardest thing here is a HumanEval
function — nothing long, nothing multi-file.
