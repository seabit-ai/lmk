# exp10 — Flash-Next oQ4e on the 96 GB Mac: where a cold read's time goes

## Purpose
In an agent session (ASV exp01) lmk with Flash-Next read the first 10k tokens of new code at 155 tok/s, while
`lmk bench` reports 675 tok/s and lmk with the 27B read the same step at 320. The rate rose through the session to
about 310. NGT-003 measured what first-time row reads cost, on Qwen4, whose 10.7 GiB table fits in the file cache.
Flash-Next's table is 29.8 GiB and, with 76 GB of weights loaded on a 96 GB Mac, about 20 GB are left for
everything else; during ASV exp01 only 6.3 GiB of the table was in memory. NGT-003 listed this case as not measured.

Question: of a cold 10k-token read, how much is rows fetched from the SSD, and does the file cache keep them?

## Method
M3 Ultra 96 GB. One temporary lmk (port 1236), Flash-Next oQ4e, `ngram_table: ssd`, `reasoning_effort: low`,
warmed with one short request. Five requests in a row, each with 1 token out, each behind its own random nonce at
the start of the system message, so the prompt cache misses (only the few tokens before the nonce can match):

| read | text | what it tests |
|---|---|---|
| A | the first 40,000 characters of Python 3.11's `dataclasses.py`, agent-shaped (system, one tool, user) | text this model has not read on this machine |
| B | the same | the same rows again, just fetched |
| C | `lmk bench`'s cold probe (one sentence repeated, ~4k tokens, no tools) | the condition of the 675 tok/s |
| D | the first 40,000 characters of `pathlib.py` | another new text |
| E | `dataclasses.py` again | does D push A's rows out of memory |

Measured per read: time to the first token (`ttftMs` of `LmkChatDone`), rate = uncached tokens ÷ that time; page-ins
of the whole system during the request (`vm_stat`); and, after each read, the share of the table in memory
(`residency.py`, copied from exp02).

Python's stdlib was picked as text that no earlier run on this machine has sent to Flash-Next. It shares common
n-grams with any Python code, so "cold" is "mostly cold".

## Expectations (written before the run)
1. A reads at 140–200 tok/s, like ASV exp01's first step. 70%.
2. B is at least twice as fast as A. 65%. If rows are the whole story B should approach the 27B-like
   compute-bound rate for 10k tokens (my guess 450–700 tok/s).
3. C reads at 600–750 tok/s, i.e. the bench condition reproduces bench. 70%.
4. D is within 25% of A. 60%.
5. E is slower than B by more than 20%: D pushed part of A's rows out. 50% (I do not know how macOS ages those pages).
6. Page-ins during A are at least 5 times those during B. 70%. During A, on the order of 10k tokens × 16 rows,
   mostly one 16 KB page each: 50k–160k page-ins.
7. The table's share in memory stays under 40% throughout (≈ 12 GiB). 60%.

## Baseline
ASV exp01 lmk-fn step 0: 9,830 new tokens in 63.1 s (155 tok/s). docs/benchmarks.md: 675 tok/s (4,034 tokens).

## Run
`./run.sh`

## Result (2026-12-11, lmk 0202a95, engine ad2fd74)

| read | tokens (none cached) | first token | rate | page-ins during it | table in memory after |
|---|---|---|---|---|---|
| (before the server started) | | | | | 5.73 GiB (19.2%) |
| (after load) | | | | | 5.15 GiB (17.3%) |
| A, dataclasses.py, new | 10,522 | 41.2 s | 255 tok/s | 351,172 | 8.06 GiB (27.0%) |
| B, the same again | 10,523 | 16.8 s | 626 tok/s | 1,076 | 7.33 GiB |
| C, bench probe | 4,063 | 6.8 s | 598 tok/s | 2,202 | 7.35 GiB |
| D, pathlib.py, new | 10,127 | 30.6 s | 331 tok/s | 250,403 | 9.32 GiB (31.3%) |
| E, dataclasses.py again | 10,523 | 16.6 s | 635 tok/s | 870 | 8.84 GiB |

One run. Each read missed the prompt cache entirely (0 cached tokens).

Against the expectations:
1. Missed, on the slow side of my guess being wrong the other way: A read at 255 tok/s, faster than ASV exp01's 155.
   Not explained by this run; ASV's step 0 was other text (lmk's own README in a longer agent prompt).
2. Held: B is 2.45× A, at 626 tok/s.
3. Missed narrowly: 598 tok/s against the 600–750 I gave; bench's table entry is 675.
4. Missed: D was 30% faster than A (331 against 255), with 29% fewer page-ins. Two Python files share many rows.
5. Missed: E (635) is as fast as B (626). D did not push A's rows out; the file cache kept them.
6. Held, far beyond: 351k page-ins during A against 1k during B.
7. Held: at most 31.3% of the table in memory.

Derived, not measured separately:
- With the rows in memory, Flash-Next reads 10k tokens at about 630 tok/s. All of the difference between A and B
  (24.4 s) comes with page-ins: about 70 µs per page-in, one after another.
- 351k page-ins for 10.5k tokens is 33 per token, against 16 rows per token. The table keeps each row's weights,
  scales and biases in three separate arrays (`ngram-table.json`: `weight`, `scales`, `biases`), so one row can touch
  three pages. Whether that is the reason for the 2× was not checked.
- The share of the table in memory grew by less than the pages read (2.9 GiB against ~5.4 GiB at 16 KB a page-in):
  other pages were dropped meanwhile.
