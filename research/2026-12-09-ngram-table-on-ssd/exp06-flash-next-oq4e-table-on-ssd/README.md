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
