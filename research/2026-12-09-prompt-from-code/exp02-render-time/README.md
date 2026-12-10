# exp02 — time to build the prompt: code against template

## 目的
Acceptance 5 of the design's point 5: what building the prompt costs per request on each path, at two sizes.

## 方法
`probe.py`, tokenizer only (no model loaded): lmstudio-community/Qwen3.8-27B-MLX-4bit's tokenizer through mlx-lm's
wrapper, `reasoning_effort: low`. An agent-shaped conversation — system prompt, two tools, then rounds of
(assistant tool call, tool result of about 1,500 tokens cut from this repo's own docs) — grown to about 30k and
about 130k tokens. Per path and size: `render()` then `tokens()`, which is what `prepare_chat` does on every
request; 7 repetitions, median and minimum reported. The resident service is up and idle; nothing else is running.

## 预期（跑之前写）
1. Tokens equal between the two paths at both sizes (95% — the integration test already compares smaller ones).
2. The code path takes no longer than the template path at both sizes (65%). The template path renders the Jinja
   template twice and marks every string; the code path walks the messages twice and calls the encoder once per
   stretch of text between markers — about four calls a message — which could cost more than one big call.
3. Both paths under 0.5 s at 130k tokens (60%).

## 运行
`./run.sh`

## 结果
Run 2026-12-09, lmk bc926fe (`raw/result.txt`).

| conversation | prompt tokens | code path, median | template path, median | tokens equal |
|---|---|---|---|---|
| 42 messages | 58,765 | 50.0 ms | 47.0 ms | **no** |
| 178 messages | 252,858 | 243.8 ms | 175.2 ms | **no** |

Against the expectations:
1. **Failed.** The tokens differ, in 39 places at the smaller size. I had not thought about what the text was: this
   repo's design documents spell the markers (`<think>`, `<|im_end|>`, `<tool_response>`) dozens of times. At
   every one, both paths keep the spelling as text but cut it differently: the template path (transformers'
   sanitizing) encodes the spelling on its own, so `` `<think>` `` is `` ` `` `<th` `ink` `>` `` ` ``; the code path
   at bc926fe encoded the whole stretch at once, so the same characters are `` `< `` `think` `` >` ``. → PFC-001.
2. **Failed** at the larger size (244 ms against 175 ms), held within noise at the smaller (50 against 47).
3. Held: both under 0.5 s — at 253k tokens, not the 130k I meant.

My sizes are wrong too: I assumed 4 characters a token and this text runs at about 2; the conversations are about
twice what the README says (59k and 253k instead of 30k and 130k).

The code changes after this (PFC-001), so the timing is run again as exp05 with the sizes corrected.
