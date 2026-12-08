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
Run 2026-12-08, lmk 1943cb5, M3 Ultra 96 GB, one request at a time, KV 16-bit, temperature 0. It took three builds of
the engine change; the arms are named after them. `ttftMs` from `LmkChatDone`; "first" is the probe's own clock.

| arm | engine | step 2: source · restoreMs · ttftMs · first | step 3 |
|---|---|---|---|
| `27b-30k-old` (31.5k tokens, effort low) | 19005d2 | disk · 419 · 1,882 · 1.91 s | disk · 436 · 972 · 1.01 s |
| `27b-30k-new` | v1 | disk · 418 · 1,885 · 1.93 s | disk · 441 · 979 · 1.02 s |
| `27b-30k-v2` | v2 (24b9292) | memory, 98 trimmed · 12 · 444 · 0.49 s | memory, 72 trimmed · 11 · 396 · 0.43 s |
| `27b-30k-v3` | v3 (8f1aeee) | memory, 98 trimmed · 11 · 445 · 0.47 s | memory, 72 trimmed · 10 · 397 · 0.43 s |
| `27b-30k-v3-draft` (MTP draft on) | v3 | memory, 97 trimmed · 11 · 473 · 0.50 s | memory, 71 trimmed · 10 · 423 · 0.45 s |
| `q4-100k-new` (107k tokens) | v1 | **request failed** (below) | — |
| `q4-100k-v2` | v2 | disk · 949 · 1,325 · 1.42 s | disk · 958 · 1,444 · 1.53 s |
| `q4-100k-v3` | v3 | memory, 40 trimmed · 30 · 198 · 0.29 s | memory, 101 trimmed · 32 · 301 · 0.40 s |

The three builds:
- **v1** (uncommitted working tree; its diff is not kept): the state taken at the very end of the prompt, put back
  on the cache thread. On the 27B it never applied: the template opens thinking with `<think>` + `"\n"` and
  writes a past turn without reasoning as `<think>` + `"\n\n"` + `</think>`, so the two prompts part ways at the
  last prompt token, one before the kept state (2k check: shared 2,015 of a 2,016-token prompt). On Qwen4 the
  prompts share the whole prompt and the path was taken, then the generation thread died on
  `There is no Stream(gpu, 2) in current thread` and the request returned an error.
- **v2** (24b9292): the state taken one token before the end (the final prefill call is one token on models with
  recurrent layers), arrays evaluated after the trim, still on the cache thread. 27B: works. Qwen4: the
  evaluation raised `There is no Stream(gpu, 1)` on the cache thread, which the engine treats as a miss — disk.
- **v3** (8f1aeee): the cache thread only checks that going back is possible; the generation thread does it.

Against the expectations:
1. Memory with `hotTrimmedTokens` > 0 and `restoreMs` under 60 ms: **holds in v3** (10–32 ms). v1 and v2 did not
   get there; I had not expected either failure.
2. First token of step 2: 27B 1.91 s → 0.47 s (expected "under 1 s", holds); Qwen4 1.37 s (exp25) / 1.42 s (v2,
   same day, disk) → 0.29 s (expected "under 0.5 s", holds).
3. Every step right in every arm that answered. The 27B's answers are the same text in `old` and `v3`
   (same `completionTokens`, 97 / 71 / 71).
4. `promptSurpriseMean`: 27B step 2 0.678 (old, disk) against 0.0013 (v3); step 3 0.209 against 0.068. Qwen4 step 2
   1.131 (v3) against 1.131 (v2, disk), step 3 0.637 against 0.764. Not higher anywhere. The numbers are not
   like for like on the 27B: the disk path restores further back and scores more of the earlier turn.
5. With the draft on: same path, 42 of 56 drafted tokens accepted in steps 2 and 3, as in `27b-30k-new-draft`
   where the steps came from disk.

**What it costs the path that already worked.** The one-token final call is one more model call per request on
these models. Qwen4 at 107k with thinking off (the next step comes from memory either way), first token of
steps 2 / 3:

| engine | arms | ttftMs step 2 | ttftMs step 3 | probe's clock |
|---|---|---|---|---|
| 19005d2 | `q4-100k-old-off`, `-b` | 143, 140 | 146, 148 | 0.23 / 0.24 s |
| v3 | `q4-100k-v3-off`, `-b`, `-c` | 178, 182, 173 | 249, 240, 248 | 0.27–0.28 / 0.33–0.34 s |

About 40 ms on step 2 and 100 ms on step 3. The step-3 prompts differ (107,288 against 107,320 tokens): with the
call split the greedy answer of step 2 came out with different words. Why step 3 costs more than step 2 was not
looked into. Not measured: the same cost on the 27B, or at other sizes.

A variant that avoids this cost was built and dropped (owner, 2026-12-08: not worth the complexity): lmk worked out
from the template how many tokens it rewrites (27B with thinking on: 1; Qwen4, or thinking off: 0) and passed
that per request, so only the 27B with thinking on paid for the split. It worked in 2k-token checks on both
models; it was not run at these sizes.
