# exp06 — Flash-Next, Jundot's oQ4e build, n-gram table on SSD

## Purpose
exp03's 3-bit build loads and fits but writes garbage, for a reason that is not the table (exp05). Does a
build made with mlx-vlm's own converter work here, and does it leave room for a conversation?

## Method
As exp03, same machine and lmk settings (thinking off, no draft model, `model.ngram_table` left out), with
`Jundot/Qwen3.8-Flash-Next-oQ4e-mtp` @b1fed83: 107.7 GB, of which the table is 32.0 GB (4-bit, group size 32,
spelled `shards.N`), the routed experts 69.4 GB. What is loaded: 75.7 GB = 70.5 GiB; with lmk's 3 GiB of
headroom that is 73.5 of the 77.76 GiB this Mac gives a model. The resident lmk is stopped for the run.

## Expectations (written before the run)
1. It answers: `lmk bench` says the answer matches. 55%. (45%: mlx-vlm 0.8.3 is wrong on every Flash-Next,
   and this build writes garbage too.)
2. `lmk holds` after load: 70–71 GB. 80% if it loads.
3. The context lmk offers: 70,000–120,000 tokens (4.3 GiB left, at roughly Qwen4's 46 KB a token). 50%.
4. Decode: 20–35 tok/s (the 3-bit build's card reports 28 under another runtime on an M3 Studio). 60% given 1.
5. Cold read of 4k tokens with rows from SSD (`lmk bench`): 150–400 tok/s; read B of the 34k conversation:
   45–60 s (exp03's garbage-weight build did it in 52.6 s; the arithmetic is the same). 60%.
6. Read A minus read B: 80–150 s (exp03: 116 s). 60%.
7. Agent tasks, given 1: at least 13 of 15. 60%. (The script counts the no-tool task right whenever no tool is
   called; exp03 showed that says nothing when the text is garbage, so `raw/tasks.jsonl` gets read too.)

## Baseline
exp03 for memory and read times; none for answers.

## Run
`./run.sh`

## Result (2026-12-10, lmk 10fdbb3, engine d0fd05d) — it works

| | |
|---|---|
| lmk decided for SSD by itself | yes: 29.8 GB of the model stays on SSD |
| time to load | 41 s |
| lmk holds after load · after the reads · after the tasks | 70.6 · 72.0 · 70.8 GB |
| context lmk offers | 72,448 (the engine's fit: baseline 70.58 GiB, 30,768 B/token of KV, 5,120 B/token of inputs) |
| `lmk bench`: answer | matches the reference |
| `lmk bench`: cold read, 4,034 tokens (rows from SSD) | 658 tok/s, 6.1 s |
| `lmk bench`: next step, from the disk cache | 0.07 s |
| `lmk bench`: decode, prose · code | 29.6 · 31.4 tok/s |
| read A (34,099 tokens with tools, rows from SSD) | 189.5 s |
| read B (same rows) | 96.2 s — 354 tok/s |
| table bytes in memory after load · read A · read B | 0.0 · 9.23 · 9.49 GiB of 29.81 |
| five answers at temperature 0 | all five are answers; the tools prompt called `shell` with `wc -l README.md` (`raw/answers.json`) |
| agent tasks, thinking off, the model's sampling | 15 of 15 (`raw/tasks.jsonl` read: tool calls and arguments are the right ones) |
| memory free on the machine during the run | 17–20% |

Against the expectations:
1. Held. So mlx-vlm 0.8.3 runs Flash-Next; exp03's garbage belongs to that 3-bit build.
2. Held: 70.6.
3. Held, at the low end: 72,448.
4. Held: 30 tok/s.
5. First half **failed** on the high side (658 tok/s at 4k, expected 150–400); second half **failed** on the
   slow side (read B 96 s, expected 45–60). The 34k read runs at about half the speed of the 4k one. I did not
   look into why (long prompt, rows still arriving — the table's share in memory still grew during read B —
   or the little memory left).
6. Held: 93 s.
7. Held: 15 of 15.

Not measured here: thinking on; more than one request; anything about how good its answers are beyond the
three tasks; a second long conversation while the first one's rows fill the file cache.
