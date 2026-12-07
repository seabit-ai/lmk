# exp02: the same probe on Qwen3.8-27B 4-bit

Date 2026-12-07. Same machine, same upstream engine tree and venv as exp01.

## Question

The owner asked for Qwen4-35B-A3B next to the 27B dense model. The 27B numbers in
`docs/benchmarks.md` come from `lmk bench` on our fork; exp01's come from `spike.py` on
upstream. This runs exp01's `spike.py`, unchanged, on the 27B so the two columns share
a probe, an engine and a day.

## Method

`spike.py` here: exp01's as committed in `b7f446d` with one word changed (below), with
`lmstudio-community/Qwen3.8-27B-MLX-4bit` at `6067b15` (the default model's weights).
Everything else as exp01: upstream `bfe8e16`, no draft, fp16 KV cache, greedy, one
request at a time, single run. Baseline: exp01 run 2.

## Expectations (written before the run)

| # | What | Expected | Confidence |
|---|---|---|---|
| 1 | Cold prefill, ~6.8k tokens | 310–330 tok/s, so about 21 s to first token | high — `lmk bench` has said 314–324 on every engine version since September |
| 2 | Decode, short prompt, thinking off | 38–41 tok/s | high — 39.5 in `lmk bench` |
| 3 | Next step, first token | 0.5–1.0 s: 109–227 uncached tokens at ~320 tok/s plus the restore | medium |
| 4 | MLX active memory after load | 15–16 GiB | high |
| 5 | Prompt token counts | within a few tokens of exp01's (same vocabulary, different template) | medium |
| 6 | The literal `<think>` in a user message | also becomes a control token here | medium — same Jinja-then-tokenize path |

## Run

```sh
ENGINE=… VENV=… ./run.sh   # same two paths as exp01
```

## Results (2026-12-07; `raw/`, and `raw-run1-died-at-think-in-user/`)

The unchanged script died at its first render: Qwen3.8's template accepts efforts
`xhigh`, `medium`, `low` and rejects `high`, which exp01's think-in-user step used.
`spike.py` here differs from exp01's in that one word (`high` → `low`). Home paths in
the logs are rewritten to `$HOME`.

| # | What | Expected | Got |
|---|---|---|---|
| 1 | Cold prefill | 310–330 tok/s | **334 tok/s** (6,778 tokens, 20.3 s to first token) — just above my range |
| 2 | Decode, short prompt, thinking off | 38–41 | **39.7 tok/s**; 38.1–38.5 behind the 6.8k prompt |
| 3 | Next step, first token | 0.5–1.0 s | **0.63–0.84 s** |
| 4 | MLX active memory after load | 15–16 GiB | **14.95 GiB**; peak over the run 18.58 |
| 5 | Prompt token counts | within a few of exp01's | 6,778 against 6,765 |
| 6 | Literal `<think>` from a user | control token | **yes** |

Not expected and not explained: the request with a tool decoded at 21.0 tok/s (49
tokens), against 38–40 everywhere else in this run. One sample.

## Side by side (same script, same engine `bfe8e16`, same day, single runs)

| | Qwen3.8-27B 4-bit | Qwen4-35B-A3B 4-bit (exp01 run 2) |
|---|---|---|
| download | 16.1 GB | 32.2 GB |
| memory after load / peak in this run | 14.95 / 18.58 GiB | 30.33 / 32.61 GiB |
| a 6.8k-token prompt never seen: first token | 20.3 s (334 tok/s) | 4.2 s (1,604 tok/s) |
| next step of that conversation: first token | 0.63–0.84 s | 0.24–0.31 s |
| decode, short prompt, thinking off | 39.7 tok/s | 69.4 tok/s |
| decode behind the 6.8k prompt | 38.1–38.5 tok/s | 60.0–60.5 tok/s |
| decode on the tool-call request | 21.0 tok/s | 70.1 tok/s |
| engine's per-token cache estimate | 65,536 B | 25,640 B |
| engine's fitted context on 96 GB | 262,144 (the model's maximum) | 1,033,216 |

Both without a draft model and with a 16-bit KV cache. lmk's shipped 27B configuration
adds speculative decoding (41–45 tok/s prose, 55–60 code in `docs/benchmarks.md`);
nothing comparable was run for Qwen4. Nothing here says which model answers better.
