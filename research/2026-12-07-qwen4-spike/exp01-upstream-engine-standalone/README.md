# exp01: Qwen4-35B-A3B on the upstream engine, no lmk in the loop

Date 2026-12-07. Machine: M3 Ultra, 96 GB, macOS 27.2.1. The resident lmk service
(a 27B 4-bit, 15.7 GB) stays up during the run.

## Question

Before spending days rebasing our engine fork: does the model lmk's user would get
load and behave on the engine code we would rebase onto, and does the thing lmk
exists for — the next step of a conversation starting in about a second — hold on
this architecture?

## Method

- Engine: **upstream** `lmstudio-ai/mlx-engine` at `bfe8e16` (2026-12-05, its three
  Qwen4 commits included), extracted with `git archive`, with a venv built from that
  commit's own `requirements.txt` (mlx 0.32.5, mlx-vlm `d3effe6`, transformers 5.26.0).
  None of our fork's patches: no KV quantization, no speculative decoding, no seed,
  prefill chunk at upstream's default.
- Model: `lmstudio-community/Qwen4-35B-A3B-MLX-4bit` at `6a3a6ed` (2026-12-04),
  32.2 GB download, fetched with `hf download` into the shared HF cache — the copy
  `lmk pull` would fetch.
- `spike.py` drives `mlx_engine.generate` directly, the way
  `research/2026-09-19-lmk-spike/exp01-engine-standalone` did: `load_model(...,
  max_seq_nums=2)` (the batched path lmk uses), then one process, in order:
  1. **layout** — cache class per layer; MLX active memory after load.
  2. **A-cold** — ~6k-token system prompt + question A, greedy, `reasoning_effort: low`.
  3. **B-fork** — same system prompt, a different question.
  4. **A-next** — A's conversation with the model's answer appended and a new user
     turn: the shape of an agent's next step.
  5. **decode** — a 400-token story, thinking off, greedy.
  6. **tools** — one request with a `read_file` tool; keep the raw text.
  7. **think-in-user** — token ids of a user message containing the literal `<think>`.
- One request at a time. Each number below is one run, not a median.

## Expectations (written before the run)

| # | What | Expected | Confidence |
|---|---|---|---|
| 1 | Loads on the batched vision path (`BatchedVisionModelKit`) | yes | high — upstream says so in #388 |
| 2 | Cache layout | 30 `ArraysCache` (Gated DeltaNet layers) + 10 `QSAKVCache` (sparse-attention layers) | high — config `layer_types` and upstream #389/#391 |
| 3 | MLX active memory after load | 29–31 GiB | medium-high — 32.2 GB of files, the vision tower in bf16 |
| 4 | B-fork and A-next: cached tokens | within 256 of the shared prefix; time to first token **under 1.5 s** | medium-high — same recurrent-state checkpoint machinery as Qwen3.5/3.8; what could break it: QSA's block-summary state, or the n-gram embedding needing the 2 tokens before the resume point |
| 5 | Cold prefill | 1,200–2,500 tok/s, guess 1,800 | low — 3B active; Gemma 4 26B-A4B (4B active) does 1,833, Qwen3.5-122B-A10B 753 |
| 6 | Decode | 80–140 tok/s, guess 110 | medium-low — same comparison (119.5 and 60.5); the sparse-attention indexer is a cost I cannot size |
| 7 | Thinking and tool-call text | `<think>…</think>` then the answer; tool call as `<tool_call>\n<function=name>\n<parameter=k>\nv\n</parameter>\n</function>\n</tool_call>` | high — it is what the shipped chat template writes for history |
| 8 | `<think>` typed by a user | tokenized as the control token 248068, not as text | medium-high — the official tokenizer notes say the Jinja path does this; upstream's bundled-tokenizer commit may have changed it |

Read after the table was written and before the run (so the table stays as it was):
mlx-vlm's `qwen4_exp/ple_storage.py` memory-maps n-gram tables instead of loading them.
If that applies to this quantized build, expectation 3 is wrong on the low side — about
19 GiB active, with the table showing up as file-backed pages instead.

Expectation 4 is measured three ways, because the client decides what the next prompt
looks like: the assistant turn sent back without its reasoning, with it, and — as the
control for the engine alone — the exact tokens the model produced. I expect the exact
tokens to hit; for the two templated forms I have no confident guess (the template
trims whitespace around reasoning and answer).

If 4 fails, lmk's reason to exist does not carry over to Qwen4 without engine work,
and the rebase estimate grows by an unknown amount.

Not covered here: restart survival of the cache (lmk's persistent store is ours, not
upstream's), two requests at once, images, sampling, long context, KV quantization,
speculative decoding.

## Run

```sh
./run.sh    # builds nothing; expects the venv and the engine tree, see the header of run.sh
```

## Results (2026-12-07; `raw/`, and `raw-run1-died-at-decode/` for the first attempt)

Two runs. The first died at step 5 on a bug in `spike.py` (see "What the first run
died of"); its steps 1–4 are a second sample of the same measurements. Home-directory
paths in its `stderr.log` are rewritten to `$HOME`.

| # | What | Expected | Got |
|---|---|---|---|
| 1 | Loads on the batched vision path | yes | **yes** — `BatchedVisionModelKit`, 13.7 s the first time, 7.1 s the second |
| 2 | Cache layout | 30 `ArraysCache` + 10 `QSAKVCache` | **yes** — 29 `ArraysCache(size=2)`, 1 `ArraysCache(size=4)` (the n-gram layer), 10 `QSAKVCache` |
| 3 | MLX active memory after load | 29–31 GiB | **30.33 GiB**; peak over the whole run 32.61 GiB. The n-gram table is in memory on this build — the mmap path I read about afterwards did not take it out |
| 4 | Next step: cached tokens, time to first token | within 256 of the shared prefix; under 1.5 s | **yes** — 6,656 of 6,765–6,883 tokens cached in every variant; first token in **0.24–0.31 s** (0.28–0.42 s in run 1) |
| 5 | Cold prefill | 1,200–2,500 tok/s, guess 1,800 | **1,604 tok/s** (6,765 tokens, 4.22 s to first token); 1,224 in run 1, the first request after the weights were first read from disk |
| 6 | Decode | 80–140 tok/s, guess 110 | **wrong, on the high side: 69–70 tok/s** on a short prompt (400 tokens, thinking off; 43 tokens with a tool), **60 tok/s** behind the 6.8k-token prompt |
| 7 | Thinking and tool-call text | `<think>…</think>` + answer; `<function=…>` tool call | **yes**, byte for byte; `</think>` is followed directly by the answer or the `<tool_call>`, no newline |
| 8 | `<think>` typed by a user | becomes control token 248068 | **yes** — two 248068 in the prompt, one of them the user's text |

Step 4 in detail (run 2; all greedy, effort low, one request at a time):

| request | prompt tokens | cached | uncached | first token |
|---|---|---|---|---|
| A-cold | 6,765 | 0 | 6,765 | 4.22 s |
| B-fork (same system prompt, other question) | 6,765 | 6,656 | 109 | 0.24 s |
| A-next, client drops the reasoning | 6,787 | 6,656 | 131 | 0.25 s |
| A-next, client returns the reasoning | 6,883 | 6,656 | 227 | 0.31 s |
| A-next, the exact generated tokens | 6,883 | 6,656 | 227 | 0.31 s |

The last two rows have the same token count, the same timings and the same output:
on this conversation the template writes an assistant turn back as the model wrote it.

Also read off the engine's own log, not measured by this experiment: its context fit
reports `full_kv=25640B/token` and fits **1,033,216 tokens** on this machine at a
512-token prefill step (500,224 at 2,048). That is the engine's estimate from a probe,
not a prompt of that length actually run.

## Where I was wrong

- **Decode speed (6).** I sized it from "3B active parameters" against Gemma 4
  26B-A4B's 119.5 tok/s. It is 69–70, close to Qwen3.5-122B-A10B's 60.5 and well above
  the 27B 4-bit's 39.5 without a draft. Active-parameter count did not predict decode
  speed across these two families. Why is not established here.
- **Memory (3) — my second thought, not my first.** The table said 29–31 GiB and that
  held; the note I added after reading `ple_storage.py` (about 19 GiB) did not.

## What the first run died of

`mlx_lm`'s tokenizer wrapper passes `enable_thinking=True` to the template unless the
caller says otherwise, and Qwen4's template raises on `enable_thinking=true` together
with `reasoning_effort=off`. So "thinking off" has to be sent as `enable_thinking:
false` with no effort at all. lmk has both settings in its config; the combination
needs a check at startup, not a 500 on the first request.

## Not established by this experiment

- Anything about lmk itself: this is upstream's engine with none of our patches.
- A conversation whose assistant turn crosses a 256-token boundary — the only case
  where dropping the reasoning could cost cache. Here every variant restored from the
  checkpoint before the assistant turn, so the three are not distinguished.
- Restart survival, two requests at once, images, sampling (everything was greedy),
  prompts longer than 6.9k tokens, memory under a long context.
- Speeds are single runs; the two runs differ by 30% on cold prefill.
