# exp07 — Qwen4: a cache made on the template path is a hit on the code path; the agent tasks with tools

## 目的
Acceptance 3 and 4 of the design's point 5 for Qwen4, under its recommended configuration (`thinking: false`).
The resident service runs the 27B, so this uses temporary servers.

## 对比基准
exp04 (27B, across a deploy): 34,172 tokens, 124 left to read. Agent tasks on Qwen4 with thinking off, template
path: 5/5 on all three (`research/2026-12-07-qwen4-spike/exp12-listing-gate`).

## 方法
`run.sh`: two temporary lmk servers on port 1299, one after the other, sharing one cache directory; `thinking:
false`, KV cache by default, no draft, the model's maximum context.
- `template`: main's code from a git worktree, where no Qwen4 renderer is registered. `probe.py` sends one
  conversation of about 30k tokens with tools, built from this repo's design documents (which spell markers), twice.
- `code`: this branch. The same request twice, then `tasks.py` of exp12 unchanged (three tasks, 5 rounds, no
  sampling parameter sent).
Each server's `LmkPromptRenderer` line is recorded; the token counts come from each request's `LmkChatDone` line.

## 预期（跑之前写）
1. `template` server says `renderer: template`, `code` server says `renderer: code` (95%).
2. `template-2`: under 1,100 tokens not from the cache (85%).
3. `code-1`: the same prompt token count as `template-1` (90%), restored from disk, and under 1,100 tokens not from
   the cache (80%).
4. Tasks: 5 of 5 on all three (80%).

## 运行
`./run.sh`

## 结果
Run 2026-12-09, branch e75fdd4 against main ed015cd, engine d0fd05d (`raw/run.log`, `raw/result.txt`,
`raw/tasks.jsonl`, `raw/status-code.txt`). The first server logs `renderer: template`, the second `renderer: code`.
The conversation is 33,980 prompt tokens; both servers report 5 marker spellings kept as text.

| request | server | prompt tokens | not from the cache | restored from |
|---|---|---|---|---|
| `template-1` | main (template) | 33,980 | 33,980 | — |
| `template-2` | main (template) | 33,980 | 1 | memory |
| `code-1` | the branch (code) | 33,980 | **188** | disk, 33,792 tokens |
| `code-2` | the branch (code) | 33,980 | 1 | memory |

Agent tasks on the code server, 5 rounds, the model's own sampling: read-then-edit **5 of 5**, no-tool question
**5 of 5**, integer argument **5 of 5**; 22 requests answered, none failed.

Against the expectations: all four held.

Not measured: thinking on; speculative decoding (this model has no draft configured); long agent sessions.
