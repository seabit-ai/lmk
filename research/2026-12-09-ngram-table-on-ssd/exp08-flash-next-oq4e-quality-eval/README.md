# exp08 — how good are Flash-Next oQ4e's answers, thinking off and at low, served by name

## Purpose
exp07's tasks cannot tell the thinking settings apart. The model's page needs one recommended setting, and
a sentence on how its answers compare with the 27B and Qwen4 on the evaluation those pages quote.

## Method
The harness and data of `research/2026-09-23-intelligence-27b-vs-122b`, unchanged, as in
`research/2026-12-07-qwen4-spike/exp15-quality-eval`: 50 GSM8K problems, 40 HumanEval problems, 10 format
constraints, 5 multi-step tool tasks; every item 3 times, the model's own sampling, max_tokens 8000, two
requests at a time. One temporary lmk per arm on port 1236, configured **by name**
(`model: {name: qwen3.8-flash-next-oq4e}`, the entry in the working tree) with nothing about the table: lmk
is to put it on SSD by itself. M3 Ultra 96 GB, resident lmk stopped. No draft model, KV 16-bit.

Arms: `fn-off` (`thinking: false`), then `fn-low` (`reasoning_effort: low`). Before the first arm's
evaluation, `lmk bench` against it (rows in the file cache from exp07, unlike exp06's bench).
The template's default, xhigh, is not run: the owner's word on exp15 was not to spend time on more levels
with a test this easy.

## Baseline
exp15, same harness, 2026-12-07, after regrading (4 disputed math items left out; code by whether it passes):
27B at low 138/138 · 120/120 · 30/30 · 15/15, 11 s an answer; Qwen4 off 137/138 · 113/120 · 25/30 · 15/15, 5 s.
Not the same day and not the same lmk commit; the 27B control held between September and December.

## Expectations (written before the run)
1. Served by name, lmk leaves the table on SSD and offers 72,448 tokens. 85%.
2. Math as graded: 138–146 of 150 in both arms. 65%.
3. Code as graded: at least 115 of 120 in both arms, at or above Qwen4's 113. 55%. (A much larger model; I
   have seen nothing of its code.)
4. Format: 25–30 of 30. 60%. Tools: 15/15 both arms. 75%.
5. Median seconds per answer: 8–20 s with thinking off, more at low. 60%. Slower than the 27B's 11 s at low
   in the low arm: 75%.
6. `lmk bench` with rows already in the file cache: prefill at 4k above exp06's 658 tok/s. 60%. Decode 28–32. 80%.
7. No guess at which arm wins.

## Run
`./run.sh`
