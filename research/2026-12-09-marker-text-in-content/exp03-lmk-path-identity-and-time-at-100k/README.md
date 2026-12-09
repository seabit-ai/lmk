# exp03 — lmk's new token path on a 100k-token conversation: same tokens, how much time

## 目的
lmk now gets a request's tokens from `TemplateChatFormat.tokens` (transformers' sanitize option, every added token
a control token) instead of tokenizing the rendered string. On a long agent conversation: are the tokens the same
as before when no message spells a marker, and what does the new path cost before a request is admitted?

## 对比基准
exp01 / exp02 (a 250–400-token conversation, the tokenizer called directly). Here: lmk's own class, mlx-lm's
tokenizer wrapper as the engine holds it, about 100k tokens.

## 方法
`probe.py`, tokenizers only (no weights), `qwen3.8-27b-4bit`, `qwen4-35b-a3b-4bit`, `gemma-4-26b-a4b-4bit`, M3
Ultra. A conversation of 150 tool-call turns, each tool result about 650 tokens of made-up Python and log lines
(no marker text), with a tools list. Timed, best of 3: `render` (the string, as today), `tokenize` (the string to
tokens, what the engine did), `tokens` (the new path: a second render + tokenization in pieces).
Then the same conversation with exp17's `server.log` (four planted ChatML markers) as one tool result.

## 预期（跑之前写）
1. Ordinary conversation: `tokens` gives exactly the list `tokenize(render)` gives, on all three (90%).
2. The new path takes longer than `tokenize` alone by less than 0.5 s at ~100k tokens (60%). I have no measurement
   of either; the library renders once more and encodes several hundred pieces.
3. Planted (Qwen tokenizers): 4 marker spellings reported as kept as text, and the count of `<|im_start|>` ids is
   the same as in the ordinary conversation (90%). On Gemma the planted ChatML strings are not markers at all: 0
   reported, tokens equal to today's (85%).

## 运行
`../../../.venv/bin/python -P probe.py > raw/result.txt 2>&1` (from this folder; `-P` so `lmk` comes from PYTHONPATH)

## 结果
Run 2026-12-09, lmk ab0bdd2, tokenizers only, M3 Ultra (`raw/result.txt`). The first start failed on a harness
mistake of mine (`load` wants a `Path`); fixed in `probe.py`, nothing else changed.

| | tokens | identical to before | render | tokenize (before) | tokens (now) |
|---|---|---|---|---|---|
| 27B | 137,440 | yes | 0.004 s | 0.109 s | 0.104 s |
| Qwen4 | 136,552 | yes | 0.010 s | 0.091 s | 0.091 s |
| Gemma 4 26B | 135,238 | **no** | 0.080 s | 0.059 s | 0.129 s |

Planted, Qwen tokenizers: 4 kept as text, `<|im_start|>` ids 305 / 306 — the ordinary conversation's count (before:
307 / 308); decodes to the prompt.

Against the expectations:
1. **Wrong for Gemma — a bug in what I had just written.** `tokens` called the transformers tokenizer directly,
   `render` goes through mlx-lm's wrapper, and the wrapper adds a template argument of its own (thinking on unless
   told). On Gemma the two rendered different prompts: the new tokens lacked the `<|think|>` line of the system
   turn. exp01 and exp02 could not see it (they call the tokenizer directly on both sides); the Qwen templates
   happen to default the same way. Fixed after this run: `tokens` goes through the same object as `render`, and
   tokens that hold more markers than the prompt spells are discarded with a warning. Rerun: exp05.
2. Held with room to spare on the Qwen tokenizers: no measurable added time (my guess of "several hundred pieces"
   costing something was wrong). Gemma's 0.07 s is from the run with the bug.
3. Held for the Qwen tokenizers; Gemma's line is void (the bug).
