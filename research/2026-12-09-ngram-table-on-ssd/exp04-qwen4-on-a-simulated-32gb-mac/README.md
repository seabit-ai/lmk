# exp04 — Qwen4 with its table on SSD, on a simulated 32 GB Mac

## Purpose
exp02's second read was fast again because the rows it had fetched stayed in the file cache, on a machine
with 60 GB unused. On a 32 GB Mac the model would hold 20 GB and leave little for a file cache. Do repeated
long reads stay fast there, or does every read pay the SSD price?

## Method
Same machine and model as exp02, lmk's own code this time (`model.ngram_table: ssd`, lmk commit in
`raw/run.log`), `context_length: 65536`, thinking off. Before lmk starts, `ballast.py` pins 64 GiB (`mlock`),
which leaves 32 GB for macOS, lmk and the file cache together. The resident lmk is stopped for the run.
Weight files are a copy that was never in the file cache (as exp02).

Four reads of the 34k-token conversation, each with one word changed in the first message so the prompt
cache misses and nearly all rows repeat. After each: the table's bytes in memory (`mincore`), and the
system's free memory, file cache, compressor and swap.

**What this is not:** a 32 GB Mac. The GPU, the SSD and the core count are the M3 Ultra's; macOS sizes some
of its own use by installed memory; lmk and the engine still see a 77.76 GiB working set (hence the fixed
`context_length`). It answers only the file-cache question.

## Expectations (written before the run)
1. The ballast pins and the model loads: 80%. (64 GiB pinned + about 20 GiB the model wires is near the
   system's 78.7 GiB wire limit; if MLX cannot wire, I expect it to run unwired, not to fail.)
2. Read A: 60–80 s, as exp02's 68 s. 70%.
3. Reads B–D: under 35 s each, i.e. the 5.6 GiB of fetched pages fit beside 20 GB of model in 32 GB. 50%.
   Otherwise somewhere between 35 and 70 s (part of the pages dropped): 40%. Worse than read A: 10%.
4. No swap growth during the reads: 60%.

## Baseline
exp02: read A 68.0 s, read B 25.8 s, 5.6 GiB of the table in the file cache after one read.

## Run
`./run.sh`

## Result (2026-12-09, lmk 8f76a6e) — stopped by hand, says nothing about the question
The ballast pinned and the model loaded (19.6 GB, as before). Read A never finished: I stopped the run about
three minutes into it (exp02's read A took 68 s). Seen just before stopping (typed from the terminal, not in
`raw/`): memory free 5%, 87 GiB wired, swap 10.7 of 11.3 GB in use, the lmk process's resident size 0.47 GiB.
`raw/run.log` has the state after load: compressor at 14.3 GiB, file cache down to 3.4 GiB.

Against the expectations: 1 held in the letter (it loaded) and failed in what I meant by it — the model's
memory was wired on top of the ballast, 84 GiB together, and the rest of the machine was squeezed into what
was left. 2–4: no data.

Why this does not answer the question: the 32 GB that were left also had to hold everything else running on
this machine at that moment (a desktop session, an IDE, a 91 GB download in progress with its file cache),
on a macOS configured for 96 GB. The machine swapped before the table's rows were ever the issue. Whether a
real 32 GB Mac does the same with a 20 GB model I cannot tell from this, in either direction.

Consequence taken: nothing is claimed for Qwen4 with its table on SSD on a Mac where the whole model does not
fit. The listed Qwen4 stays "needs at least 48 GB", and left to choose, lmk keeps its table in memory.
Not rerun with a smaller ballast: a 40-something GB machine is not a Mac anyone has, and the method's flaw
(everything else shares the remainder) stays.
