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
