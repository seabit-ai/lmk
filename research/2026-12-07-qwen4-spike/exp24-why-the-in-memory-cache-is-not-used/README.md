# exp24 — the engine keeps the last conversation in memory; why does the next step read from disk anyway?

## 目的
The engine holds one finished request's whole state in memory ("hot") and prefers it for the next request
(`prompt_cache/coordinator.py`). In our logs it almost never serves: exp14 (one request at a time, thinking on)
0 of 2 follow-ups; exp17 16 of 3,561 and 7 of 3,285 — but exp17 ran two conversations at once, and one slot cannot
hold two, so only exp14 is clean and it is two steps. Hypothesis, read from the code and not run: the slot holds
prompt + generated tokens; the next prompt re-renders the previous answer; where the two differ the held state
must be trimmed back; `_trim_prompt_cache` trims only if **every** layer's cache is trimmable; the recurrent-state
layers of the Qwen hybrids are not; the entry is dropped and the disk checkpoint (a multiple of 512) is used.

## 对比基准
None earlier; the arms are compared with each other.

## 方法
A temporary lmk (port 1299, one request at a time), started through `serve_instrumented.py`, which wraps the
coordinator's `_load_hot_restore_plan` to print, per request: the held entry's length, the common prefix with the
new prompt, the tokens to trim, which cache classes refuse to trim, and whether the hot entry was used. No
product code is changed. `probe.py` runs one conversation of five short turns, strictly one after another:
plain questions, with a tool call in turn 3 and its result in turn 4 (`tools` on every request). Arms:
`q4-off` (thinking false), `q4-low`, `27b-low`, `27b-off`. From `LmkChatDone`: `restoreSource`, `restoredTokens`,
`promptTokens`, `restoreMs`. M3 Ultra 96 GB; prompts are a few hundred tokens, so times here say nothing about
long conversations — only which path is taken.

## 预期（跑之前写）
1. Thinking on (`q4-low`, `27b-low`): every follow-up is `disk`; the instrument shows trim > 0 and a recurrent
   cache class refusing (85%).
2. Thinking off, plain-text turns: the re-rendered answer equals what was generated, trim = 0, `hot` (60%). I am
   not sure the held tokens and the re-rendered turn agree on the end-of-turn token and the newline after it; if
   they do not, it is `disk` here too.
3. The turn after a tool call (turn 4): `disk` in every arm (65%) — the template re-renders the call's JSON.
4. Where a step is `hot`, `restoreMs` is under 20 ms; where `disk`, it is whatever the disk gives at this size
   (tens of ms): the saving only matters for long conversations, which this run does not measure.

## 运行
`./run.sh` (after exp23 has finished: one GPU, one port).

## 结果
2026-12-08, lmk eaa5db4, engine 19005d2. `raw/serve-<arm>.log` (the `hotPlan` / `hotLoad` lines are the
instrument's), `raw/probe-<arm>.jsonl`. Follow-up steps served from memory, of 4 per arm:

| arm | client sends back | from memory | the others |
|---|---|---|---|
| `q4-off`, `q4-low`, `27b-low`, `27b-off` | the whole assistant message, `reasoning_content` included | 4 of 4 each (trim 0, `restoreMs` 0–2) | — |
| `q4-off-content-only` | role, content, tool calls | 4 of 4 | — |
| `q4-low-content-only` | role, content, tool calls | 2 of 4 | trim 145 and 116 refused → one step read cold, one from disk |
| `27b-low-content-only` | role, content, tool calls | 0 of 4 | trim 103 / 98 / 50 / 40 refused → disk, 256–512 of 399–600 tokens |

The three `…-content-only` arms were added after the first four came back all "hot": my probe appended the
assistant message as lmk returned it, thinking included, so the case the hypothesis is about never occurred.

- **The mechanism is as read from the code, and it has one trigger: thinking on, and a client that does not send
  the thinking back.** Then the next prompt leaves the held tokens where the thinking began, the held state must
  be trimmed by the length of thinking + answer, `ArraysCache` (the recurrent layers) refuses in every arm, and
  the whole entry is dropped.
- With thinking off, or with the thinking sent back, the next prompt extends the held tokens exactly (trim 0)
  and the step is served from memory in a millisecond — tool calls and tool results included.
- The two `q4-low-content-only` steps that were served from memory are the ones where the model did not think.

### Against the expectations
1. Thinking on → disk every time — wrong as written: 4 of 4 from memory when the client returns the thinking.
   Right for a client that does not (0 of 4 on the 27B, 2 of 4 on Qwen4), which is what I had in mind and did
   not write.
2. Thinking off, plain text → from memory — yes.
3. The turn after a tool call → disk — wrong, from memory in every arm.
4. `restoreMs` under 20 ms from memory — yes (0–12).

### What follows
- exp13 / exp14 (107k → 1.5 s, 324k → 7.4 s for the next step) ran with thinking on and a probe that sent back
  the answer only: they measured the fallback, not what the recommended `thinking: false` gives. exp25 checks.
- exp17 ran two conversations at once: one slot, so neither was served from memory (16 of 3,561).
- The fix for the thinking-on case is small on paper: keep a copy of the recurrent state as it was at the end of
  the prompt (62 MiB on Qwen4, exp22), trim the attention cache back to there, swap the copy in. Not built.
