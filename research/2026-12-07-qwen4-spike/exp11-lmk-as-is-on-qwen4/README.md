# exp11 — lmk as it is today, pointed at Qwen4-35B-A3B: what works, what breaks

## 目的
Before wiring anything: start today's lmk (main e6124b6, engine 19005d2) with `model.path` at the Qwen4 build and
find what a user would hit — at start-up for each way of writing the thinking settings, and in an agent-shaped
conversation (tools, several steps).

## 方法
`run.sh`: a temporary lmk on port 1299, fresh home and cache per arm, one arm at a time. Model:
lmstudio-community/Qwen4-35B-A3B-MLX-4bit @6a3a6ed from the HF cache. Machine: Apple M3 Ultra 96 GB, the resident
lmk (27B) up and idle. Every arm sets `kv_cache_bits: 16` except `kv-auto`.

Start-up arms (the `model:` lines that differ):

| arm | config |
|---|---|
| default | nothing about thinking |
| low | `reasoning_effort: low` |
| xhigh | `reasoning_effort: xhigh` |
| thinking-false | `thinking: false` |
| effort-off-bare | `reasoning_effort: off` (YAML reads a bare `off` as false) |
| effort-off-quoted | `reasoning_effort: "off"` |
| false-plus-low | `thinking: false` + `reasoning_effort: low` |
| medium | `reasoning_effort: medium` (a Qwen3.8 word Qwen4 does not have) |
| kv-auto | no `kv_cache_bits` line |

For each arm that comes up, `probe.py` runs: one plain question (is the reasoning split from the answer?), then a
three-step tool conversation twice — once sending the assistant's `reasoning_content` back, once dropping it, the way
many clients do — and records each step's `cached_tokens`, time and the tool call it got. Greedy (`temperature: 0`),
single request at a time, prompts of a few hundred tokens.

## 预期（跑之前写）
- default / low / xhigh come up and answer; reasoning lands in `reasoning_content` (85%).
- thinking-false comes up; no reasoning text (80%).
- effort-off-bare: refused while reading the config, with the "must be a word" message — which does not tell the
  user what to write instead (90%).
- effort-off-quoted, false-plus-low, medium: the template rejects them; lmk exits cleanly with `LmkConfigInvalid`
  carrying the template's own sentence (75%). If wrong, I expect one of them to start and silently do something else.
- kv-auto: I do not know what the automatic choice does for a model that is not in the table (50/50 between 16 and
  a quantized setting; if quantized, the engine may refuse or fail — mlx-vlm says KV quantization is not supported
  with this model's batched attention, Q4-010).
- Tool calls come back parsed, arguments right, in every arm that starts (70% — the parser is whatever mlx-lm infers).
- With `reasoning_content` sent back, each next step finds all but the new turn in the cache (80%). With it dropped,
  the hit stops at the first assistant turn of the earlier step (65%): the template would render that turn without
  the reasoning the model actually wrote.

## 结果
One run, 2026-12-07, lmk e6124b6, engine 19005d2. `raw/run.log`, `raw/probe-<arm>.jsonl`, `raw/serve-<arm>.log`.

**Start-up**

| arm | what happened |
|---|---|
| default, low, xhigh, thinking-false, kv-auto | up in 18–22 s; context 1,033,216 (asked 1,048,576, lowered to fit 96 GB) |
| effort-off-bare | refused reading the config: "model.reasoning_effort must be a word the model's chat template knows, such as low / medium / xhigh" |
| effort-off-quoted | loaded the model, then clean exit: "Conflicting thinking settings: enable_thinking=true with reasoning_effort=off." — the user wrote no enable_thinking |
| false-plus-low | clean exit: "Conflicting thinking settings: enable_thinking=false with reasoning_effort=low." |
| medium | clean exit: "Unexpected reasoning effort medium. Supported efforts are xhigh, high, low and off." |
| kv-auto | chose 16-bit ("automatic for a 96 GB Mac") |

Every refusal exited 0. `lmk status` in the default arm says "thinking on" and no effort: nothing tells the user it
is running at `high`, or that other levels exist.

**The conversation** (greedy, one request at a time, prompts 51–331 tokens)

- Reasoning is split from the answer in every arm; with `thinking: false` there is none. Tool calls parsed, right
  argument, 10 of 10 calls across the five arms.
- `reasoning_content` sent back: step 2 found 232–247 of 266–281 prompt tokens in the cache, step 3 289–301 of 319–331.
- `reasoning_content` dropped: step 2 found **0** of 266–267 in the default, low and xhigh arms (in each the dropped
  turn had 38–54 characters of reasoning); step 3 found 256–292 of 305–325. With `thinking: false` there is nothing
  to drop and both variants hit alike (232 of 267).
- Time per step 0.3–1.2 s for the short ones; the code step 1.5–2 s (off, low), 4–4.6 s (default = high), 6.7–9.4 s
  (xhigh: 447–642 tokens written, 1,089–1,884 characters of reasoning).

Against the expectations: all held except two I could not call — kv-auto (16-bit) and the size of the miss. I
expected the dropped variant to keep the prefix up to the earlier assistant turn; it kept nothing. I have not looked
at why (at 266 tokens there may simply be no stored state before the divergence), so the size of this loss in a
long conversation is **not measured** — that is the number a user would feel.

Also seen, not followed up: the model's config has a `vision_config` and lmk reports "text, image in"; no image was sent.

**Added after the owner's question ("block size is 512, what do you expect?")**: the 0 of 266 is what stored-state
granularity predicts, not a finding. The cache can resume only where a state was stored: at the end of a generation
and at block boundaries. The dropped turn diverges near token 200, before any boundary, so nothing is usable. The
same run shows the boundary at work: xhigh, dropped, step 3 — the turn before it had reasoning, and the hit is
exactly **256** of 325. So in a long conversation a client that drops the reasoning re-reads from the last boundary
before the previous assistant turn: under one block plus that turn and the new content. At the 1,300–1,600 tok/s
this model reads (exp01/exp03) that is a fraction of a second. Inferred from these two rows, not measured at length.
My expectation ("keeps the prefix up to the earlier assistant turn") ignored the granularity.
