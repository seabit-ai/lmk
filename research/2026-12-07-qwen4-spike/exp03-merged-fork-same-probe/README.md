# exp03: the same probe on our fork merged with upstream

Date 2026-12-07. Same machine, model and venv as exp01.

## Question

exp01 ran upstream's engine. lmk runs our fork. The fork was merged with upstream
`bfe8e16` today (fork branch `lmk-qwen4`, merge commit `6681160`; seven files had
conflicts, Q4-009). Does Qwen4 still load and behave the same through our decode loop,
our batch-cache promotion, our seeded sampler and our prefill chunk of 512?

## Method

exp01's `spike.py` as committed in `b7f446d`, unchanged; `ENGINE` pointed at the
fork worktree at `6681160` instead of the upstream tree. Same venv (the merge takes
upstream's requirements). Baseline: exp01 run 2.

## Expectations (written before the run)

| # | What | Expected | Confidence |
|---|---|---|---|
| 1 | Runs to the end | yes | medium — the fork's unit tests pass on the merge, but none of them holds a `QSAKVCache`; the fork's scalar-to-batch promotion and its decode loop have never seen one |
| 2 | Next step: cached tokens and first token | 6,656 cached; 0.24–0.35 s | medium-high if 1 holds |
| 3 | Decode | 66–72 tok/s short prompt | medium-high — the fork adds a per-token seeded draw, which cost nothing measurable on the 27B |
| 4 | Cold prefill | 1,450–1,650 tok/s: the fork's chunk is 512, upstream's 2,048; on the 27B that cost under 1%, on Gemma E4B 9–11% | low |
| 5 | Generated text | identical to exp01 run 2, token for token (greedy) | medium — a different prefill chunk can change float rounding |

## Run

```sh
ENGINE=<fork worktree at 6681160> VENV=<exp01's venv> ./run.sh
```

## Results (2026-12-07)

Two runs, two engine commits. Home paths in the logs are rewritten to `$HOME`.

**At the merge commit `6681160` (`raw-6681160-died-in-context-check/`): expectation 1
failed.** The first request raised inside our context check: it projects the final
hidden states through `lm_head`, and Qwen4's `return_hidden` gives the hyper-connection
state, four streams side by side (8,192 wide on this model, not 2,048). Fixed in the
fork as `c720f1e` (fold with the model's own mixer first), with a unit test.

**At `c720f1e` (`raw/`), against exp01 run 2:**

| # | What | Expected | Got |
|---|---|---|---|
| 1 | Runs to the end | yes | yes, after the fix above |
| 2 | Next step | 6,656 cached; 0.24–0.35 s | **6,656 cached; 0.26–0.32 s** |
| 3 | Decode, short prompt | 66–72 tok/s | **69.4 and 70.0** (upstream: 69.4 and 70.1) |
| 4 | Cold prefill | 1,450–1,650 tok/s | **wrong, low side: 1,305 tok/s** against upstream's 1,604 — 19% slower |
| 5 | Text identical to exp01 | yes (medium) | **no on four of the five steps behind the 6.8k prompt** — A-cold answered `</think>alpha` with no thinking where upstream thought for 99 tokens; yes on the two short-prompt steps |

Peak MLX memory over the run: 31.54 GiB (upstream 32.61).

Rows 4 and 5 are followed up in exp04 (the cause is the prefill chunk, not the merge)
and exp05/exp06 (how far the chunk moves the output).
