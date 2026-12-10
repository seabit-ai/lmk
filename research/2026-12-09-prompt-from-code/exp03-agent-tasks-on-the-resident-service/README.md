# exp03 — the three agent tasks, with tools, on the deployed service

## 目的
Acceptance 3 of the design's point 5: requests that carry `tools` — the shape agents send — still behave, under the
27B page's recommended combination.

## 方法
The branch `prompt-from-code` deployed with `make install` to the resident service, whose configuration is the
recommended combination: `reasoning_effort: low`, KV 16-bit, speculative decoding on (the original 27B head).
The model directory is the owner's vision copy of the 27B; its chat template has the same hash as the listed
repos'. `tasks.py` of `research/2026-12-07-qwen4-spike/exp12-listing-gate`, unchanged: read-then-edit in two
steps, a question that needs no tool, an integer argument; 5 rounds, no sampling parameter sent (temp 1.0,
top_p 0.95, top_k 20). Before the tasks, the startup log line `LmkPromptRenderer` is read to confirm the code path.
After them, `lmk status` for the draft acceptance — the draft must still be drafting on requests with tools.

## 预期（跑之前写）
1. `LmkPromptRenderer` says `renderer: code` (95%).
2. All three tasks 5 of 5 (75%: the tokens are the ones the template gives, so this is the model as it was; at
   temp 1.0 one wrong round in fifteen would not surprise me).
3. `lmk status` shows drafted tokens in the hundreds or more and an acceptance rate between 50% and 85% (75%).

## 运行
`./run.sh` (after the deploy)

## 结果
Run 2026-12-09 on the resident service after `make install` of the branch (build `v0.8.3-28-g0857da8`, engine
d0fd05d), `raw/run.log`, `raw/tasks.jsonl`, `raw/status-after.txt`.

- The startup line says `renderer: code`.
- Tasks, 5 rounds each, the model's own sampling: read-then-edit **5 of 5**, no-tool question **5 of 5**, integer
  argument **5 of 5**.
- `lmk status` after the tasks and exp04's two requests: 69% of drafted tokens accepted (802 of 1,167), 23 requests
  answered, none failed. Every task request carries `tools`; the count is not split by request here.

Against the expectations: all three held.

Not measured: long agent sessions; thinking off; other effort levels.
