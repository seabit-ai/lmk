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
