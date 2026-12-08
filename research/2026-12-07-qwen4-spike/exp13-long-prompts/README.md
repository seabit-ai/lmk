# exp13 — Qwen4-35B-A3B on long prompts: 30k, 100k, 300k tokens

## 目的
The table would state a 1M-token window on a 96 GB Mac (the engine's fit formula), and nothing here has gone past
6.9k tokens. Before a page says anything about long context: does it read, answer and continue at 30k / 100k /
300k, how fast, and how much memory?

## 方法
Temporary lmk (branch `qwen4-wiring`, engine 19005d2) on port 1299, lmstudio 4-bit build, KV 16-bit, effort default
(high), `max_parallel: 1`. `probe.py` builds a prompt of numbered filler lines (each a different sentence about a
made-up warehouse item) with one line near the start naming a code word, asks for the code word (step 1), then asks
a follow-up in the same conversation (step 2). Greedy, one request at a time. Recorded per size: prompt tokens,
seconds to first byte of the answer and in total, whether the code word came back, `cached_tokens` on step 2, and
`lmk status`'s memory line afterwards. Sizes run smallest first on one server, each a new conversation.
Apple M3 Ultra 96 GB, resident lmk (27B, 16 GB) up and idle.

## 预期（跑之前写）
- Reads all three sizes without error (30k 95%, 100k 85%, 300k 65% — nobody has run this model this long here, and
  the sparse attention layers are new code).
- Read speed stays within 25% of the 1,424 tok/s measured at 4k up to 100k (60%); at 300k I expect it lower, by an
  amount I cannot guess (the dense-attention share grows with context).
- The code word comes back at every size that reads (75%).
- Step 2 starts in under 1.5 s at every size, nearly everything from the cache (75%).
- Memory lmk holds after 300k: about 30.3 + 300k × 25.6 kB ≈ 38 GiB, within 3 GiB (60%).

## 结果
One run, 2026-12-07, lmk 7cd8031, engine 19005d2. `raw/probe.jsonl`, `raw/run.log`.

| prompt tokens | read (to first token) | read speed | code word | step 2: first token | step 2: from cache | lmk holds afterwards |
|---|---|---|---|---|---|---|
| 31,470 | 23.3 s | 1,351 tok/s | right | 0.75 s | 31,232 of 31,505 | 31.8 GB |
| 107,219 | 87.3 s | 1,216 tok/s | right | 1.5 s | 107,008 of 107,255 | 36.8 GB |
| 324,019 | 313 s (5 min 13 s) | 1,031 tok/s | right | 7.4 s | 323,840 of 324,055 | 41.5 GB |

Both follow-ups ("which place does line 12 name") were right at every size. No error or warning in the server log
beyond the context being fitted to 1,033,216. The 60 GB cache directory was full at the end.

Against the expectations: all three read and answered; speed held within 25% to 100k (−15%) and was −28% at 324k;
memory after 324k was 41.5 GB against my ~38 GiB (outside my 3 GiB band, on the high side — the figure is whatever
`lmk status` reports after the request, not a peak). Missed: step 2 at 324k took 7.4 s to the first token with all
but 215 tokens cached; I had said under 1.5 s at every size. Where the 7 s go (bringing 324k tokens of state back
from disk, or the 215 new tokens attending over 324k) I did not look.

Not measured: past 324k, two long conversations at once, the peak memory during the read, a conversation that grows
to this size step by step (this one arrives in one piece), and whether answers stay good on a task harder than
finding one line.
