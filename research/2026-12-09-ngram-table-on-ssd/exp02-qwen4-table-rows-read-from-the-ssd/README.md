# exp02 — Qwen4 35B-A3B 4-bit: the table's rows read from the SSD itself

## Purpose
exp01 found no cost to keeping the table on SSD, with the weight files most likely in the operating system's
file cache. What does a long cold read cost when the rows really come from the SSD — the case of a Mac with
little memory to spare, or the first long read after a restart?

## Method
Same machine, model, lmk settings and `serve.py` as exp01. New here:

- `coldcopy.py` copies the model directory with the file cache switched off on both sides (`F_NOCACHE`), so
  the copy's weight files have never been in the file cache. The prepared directory is made from the copy.
- `residency.py` asks the kernel (`mincore`) what share of the table's byte ranges is in memory. Taken after
  load, after each read.
- One server (table on SSD). Read A: the 30k conversation of exp01. Read B: the same conversation with one
  word changed in the first message, so the prompt cache misses but nearly all rows are the ones read A
  just fetched. Times are `totalMs` of each request's `LmkChatDone` (16 tokens written in each).

Check of the method inside the run: `residency.py` on the original files (read in full by exp01 a few minutes
ago) should report a large share, on the copy close to none. If it does not tell the two apart, the run says
nothing.

## Expectations (written before the run)
1. After load the table is not in memory: under 2% of its bytes. 70%. (Loading maps the files lazily and the
   table's entries are left out of the index; what I have not checked is whether the loader reads whole files.)
2. Read A is slower than exp01's 25.6 s, by 2–3 times (50–80 s). 50%. Reasoning: 33,954 tokens × 16 rows is
   about 540k lookups; each is a 144-byte row on its own 16 KB page; faults come one at a time from one
   thread; at 50–100 µs a fault that is 27–54 s added. Under 1.5 times: 30%. Over 3 times: 20%.
3. Read B is back at exp01's speed (25–27 s). 80%.
4. After read A between 5 and 9 GiB of the table is in the file cache (540k pages × 16 KB = 8.2 GiB if no two
   rows share a page). 60%.

## Baseline
exp01, `ssd` arm: 25.6 s for the same conversation.

## Run
`./run.sh`

## Result (2026-12-09, lmk 927ffb4, engine d0fd05d)

| step | table bytes in memory (of 10.73 GiB) | read of 33,954 tokens + 16 written |
|---|---|---|
| original files (method check) | 10.73 GiB (100.0%) | |
| the copy, before load | 0.00 GiB | |
| the copy, after load | 0.00 GiB | |
| read A (rows from the SSD) | 5.61 GiB after it | **68.0 s** |
| read B (same rows, prompt cache missed) | 5.22 GiB after it | 25.8 s |

The method check told the two apart (100% against 0%), so the numbers mean what they say.

Against the expectations: all four held. 1: 0.0% after load. 2: 2.66 times exp01's 25.6 s, 42.4 s added.
3: 25.8 s. 4: 5.61 GiB.

Derived, not measured separately: 42.4 s over 33,954 tokens is 1.25 ms a token the first time its rows are
fetched; over 5.61 GiB of 16 KB pages it is about 115 µs a page.

One run. The copy of 32 GB took 10 s, which is the only figure here for this SSD's sequential speed.

Not measured: a Mac where the file cache cannot keep the fetched rows (here 60 GB were unused); decode with
cold rows (16 rows a token; at the per-page figure above that would be about 1.8 ms on a 14.5 ms token, but
that is arithmetic, not a measurement); reading rows in parallel or ahead instead of one fault at a time.
