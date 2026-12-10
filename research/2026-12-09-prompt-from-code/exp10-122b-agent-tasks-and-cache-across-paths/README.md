# exp10 — Qwen3.5 122B: a cache made on the template path is a hit on the code path; the agent tasks with tools

## 目的
Acceptance 3 and 4 of the design's point 5 for Qwen3.5 122B, under its recommended configuration (`thinking: false`).

## 对比基准
exp07 (Qwen4): 33,980 tokens, 188 left to read; tasks 15 of 15. Agent tasks on the 122B 4-bit with thinking off,
template path, one round at temp 0: all correct (`research/2026-09-22-more-models/exp03-122b-thinking-off-tools`).

## 方法
exp07's `run.sh` and `probe.py` with the model changed to baa-ai/Qwen3.5-122B-A10B-RAM-48GB-MLX (see exp09 for why
this build): two temporary servers on port 1299 sharing one cache directory, `thinking: false`, no draft — first
main's code from a worktree (no renderer for this template: the template path), then this branch. The conversation
of about 30k tokens twice on each; on the second server then `tasks.py` of exp12, 5 rounds, the model's own sampling.

## 预期（跑之前写）
1. `template` server says `renderer: template`, `code` server says `renderer: code` (95%).
2. `code-1`: the same prompt token count as `template-1` (90%), restored from disk, under 1,100 tokens not from the
   cache (80%).
3. Tasks: 5 of 5 on all three (65% — one earlier round only, at temp 0, on the 4-bit build; this is the 2–3-bit
   build at temp 1.0).

## 运行
`./run.sh`

## 结果
Run 2026-12-09, branch 0456558 against main c239ae5, engine d0fd05d (`raw/run.log`, `raw/result.txt`,
`raw/tasks.jsonl`, `raw/status-code.txt`). The first server logs `renderer: template`, the second `renderer: code`.
The conversation is 34,135 prompt tokens; both report 5 marker spellings kept as text.

| request | server | prompt tokens | not from the cache | restored from |
|---|---|---|---|---|
| `template-1` | main (template) | 34,135 | 34,135 | — |
| `template-2` | main (template) | 34,135 | 1 | memory |
| `code-1` | the branch (code) | 34,135 | **87** | disk, 34,048 tokens |
| `code-2` | the branch (code) | 34,135 | 1 | memory |

Agent tasks on the code server, 5 rounds, the model's own sampling: read-then-edit **5 of 5**, no-tool question
**5 of 5**, integer argument **5 of 5**; 22 requests answered, none failed.

Against the expectations: all three held.

Not measured: the 4-bit build (same template and tokenizer files; not loaded — the owner: the 48 GB build is
enough); thinking on; long agent sessions.
