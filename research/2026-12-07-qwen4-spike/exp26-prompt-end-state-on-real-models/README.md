# exp26 — the prompt-end state on real models: does a client that drops the thinking now continue from memory, and correctly?

## 目的
exp24/25: with thinking on and a client that returns only the answer, the engine drops the conversation it holds
in memory and reads the disk checkpoint (107k tokens: 1.4–1.5 s to the first token instead of 0.23 s). The engine
change under test (working tree of `.engine/mlx-engine`, on top of 19005d2) keeps a copy of the layers that cannot
be trimmed as they were at the end of the prompt, and goes back to it. Does it take that path on real models,
is it as fast as the plain memory path, and is the restored state right?

## 对比基准
The same probe on the unchanged engine (worktree `.engine/mlx-engine-qwen4`, 19005d2), same day; exp25's
`high-content-only` for Qwen4 at 107k.

## 方法
exp25's probe (three steps, temperature 0, the assistant turns go back with their answer only), a temporary lmk
per arm on port 1299, one request at a time, KV 16-bit, M3 Ultra 96 GB. Arms `<model>-<size>-<engine>`:
`27b-30k-old`, `27b-30k-new`, `27b-30k-new-draft` (the 27B with its MTP draft on — the resident service's
configuration), `q4-100k-new` (default effort, as exp25's `high-content-only`), all with thinking on
(27B: `reasoning_effort: low`). From `LmkChatDone`: `restoreSource`, `hotTrimmedTokens`, `restoreMs`, `ttftMs`, and
`promptSurpriseMean` — the engine's own check of a restored context (how surprised the model is by its own
earlier turns given the restored state); a wrong recurrent state should show there and in the answers.

## 预期（跑之前写）
1. `new` arms: steps 2 and 3 come from memory with `hotTrimmedTokens` > 0 and `restoreMs` under 60 ms (85%).
2. First token of step 2: 27B at 30k under 1 s in `new` against about 1–1.5 s in `old` (60% — at 30k the disk
   restore is only ~0.3 s, the difference may drown in reading the new tokens with thinking on); Qwen4 at 107k
   under 0.5 s against exp25's 1.37 s (75%).
3. Answers: every step right in every arm (85%). The 27B's greedy answers in `old` and `new` are the same text
   (60%: the disk path restores at a 512 boundary and re-reads more tokens than the memory path, so small
   numeric differences are possible).
4. `promptSurpriseMean` of the `new` steps is within the range of the `old` steps (75%); a clearly higher value
   would mean the restored state is wrong.
5. With the draft on (`27b-30k-new-draft`) it works the same and drafted tokens are accepted (80%).

## 运行
`./run.sh`

## 结果
(not run yet)
