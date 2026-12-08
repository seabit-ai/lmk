# Qwen4-35B-A3B: what it is, and what it takes to list it — 2026-12-07

Owner's question: "qwen4-35B is released, when can we have it in lmk?" This folder
answers the two things that had to be known first: what the architecture is (read
from the primary sources, Q4-001..008), and whether it runs and keeps lmk's
one-second next step on the engine code we would move to (exp01).

Sources read, all on 2026-12-07: the official repo `Qwen/Qwen4-35B-A3B` at `e45bb95`
(`README.md`, `README-tokenizer.md`, `config.json`, `generation_config.json`,
`tokenizer-compat/chat_template.jinja`); `lmstudio-community/Qwen4-35B-A3B-MLX-4bit`
at `6a3a6ed`; `mlx-community/Qwen4-35B-A3B-4bit` at `8f55c01` and
`…-oQ4e-mtp` at `b2ba2a3` (model cards and configs only); upstream
`lmstudio-ai/mlx-engine` up to `bfe8e16`. Web articles about the release disagree
with each other on dates and parameter counts and are not used below.

## Q4-001 What was released

`Qwen/Qwen4-35B-A3B`, repo created 2026-12-03, Apache 2.0. Text, image and video in.
The model card's own numbers: 35B parameters with 3B activated, **plus 20B of n-gram
embedding and 2B of MTP head**; native context 1,048,576 tokens; vocabulary 248,320,
"the same BPE vocabulary as the Qwen3.5 series". There is no Qwen4-27B. The MTP head
was replaced once after release (the card says the main weights did not change).

## Q4-002 The architecture is the Qwen3.5/3.8 hybrid with four changes

40 layers, laid out as 10 × (3 × Gated DeltaNet → 1 × attention), every layer followed
by a mixture-of-experts block (256 experts, 8 routed + 1 shared, hidden 2048). The
recurrent three-in-four is the same family as Qwen3.5/3.8, which is why this model
belongs in lmk at all: a recurrent state cannot be rewound, so the next step of a
conversation is fast only if the server kept a checkpoint at the right place.

What is new against Qwen3.5/3.8:

1. **Sparse attention ("QSA") on the fourth layers.** An indexer (4 query heads, one
   shared key head, dim 128, compress ratio 4) picks a budget of 512 blocks / 2,048
   tokens to attend to. The KV side has 2 heads of dim 256. In MLX this is a new cache
   class, `QSAKVCache`: keys, values, indexer keys and positions, plus a block-summary
   memo that is rebuilt on the next forward (upstream engine `records.py`).
2. **N-gram embeddings.** A 10,000,000-row table of bigram/trigram embeddings added at
   layer 2 (`ple_layer_ids: [2]`, `ngram_size: 3`). 20.5B parameters that cost disk and
   memory but no compute: each token reads a few rows.
3. **Gated residual** with 4 branches and a rank-256 bottleneck.
4. **Reasoning effort in four levels** (`xhigh`, `high` — the default —, `low`, `off`),
   rendered as the first line of the prompt (Q4-005).

## Q4-003 The MLX builds, and which one is the customer's

| repo | date | size | what it is |
|---|---|---|---|
| `lmstudio-community/Qwen4-35B-A3B-MLX-4bit` | 2026-12-04 | 32.2 GB | converted with mlx-vlm; 4-bit with 80 tensors kept at 8-bit; ships `tokenizer.json` and the compat Jinja template; also 6- and 8-bit |
| `mlx-community/Qwen4-35B-A3B-4bit` | 2026-12-04 | 32.2 GB | converted with an **mlx-lm draft PR** (#2141); no MTP head, no video |
| `mlx-community/Qwen4-35B-A3B-oQ4e-mtp` | 2026-12-04, MTP updated 12-07 | 35.2 GB | oMLX's mixed-precision quant; **includes the MTP head** (0.86B logical weights, 0.51 GB); needs trust-remote-code for its tokenizer |

The lmstudio-community one is the candidate: it is the family of builds every Qwen
entry in `TESTED_MODELS` already uses, and it needs no remote code. Whether it carries
the MTP head is not established (its config has an `mtp` block; the weights were not
inspected).

The oQ4e card states the n-gram table is 12.8 GB of its 35.2 GB and that oMLX can
leave it on SSD (22.4 GB in memory). That is a claim from a model card, not measured
here; it matters because it would move this model from "48 GB Macs" to "32 GB Macs".

## Q4-004 The engine we pin cannot load it; upstream's can

- Ours: `ENGINE_COMMIT` `e863778`, a fork of upstream at `08f0c07` (2026-08-21) plus 24
  commits; mlx 0.32.0, mlx-vlm `2b31570` (0.6.16). No `qwen4` model directory in the
  installed mlx-vlm.
- Upstream since our fork point: 9 commits, the last three on 2026-12-04/05 —
  `8df4ffc` "Support Qwen4 with mlx-vlm 0.8.3", `a17b844` "Fit context for Qwen4 QSA
  caches", `bfe8e16` "Persist Qwen4 QSA caches in the VLM disk cache". Pins move to
  mlx 0.32.5, mlx-vlm `d3effe6` (repo moved to `Neywa-Labs/mlx-vlm`), transformers
  5.26.0, tokenizers 0.23.3, huggingface-hub 2.6.0.
- Upstream touched 23 files, +831 −379. The ones our patches also live in:
  `batch_generator.py`, `context_fit.py`, `records.py`, `patches/qwen3_5.py` (−/+42
  lines there, and its test file rewritten: 375 lines changed).

So the work is a rebase of 24 fork commits over a two-minor-version mlx-vlm jump, not
a port of the model. The last such jump (0.6.5 → 0.6.16,
`research/2026-09-24-engine-upgrade-vlm616/`) needed the speculative-verify path
re-fitted three times.

## Q4-005 What the chat template does that lmk has to match

Read from `tokenizer-compat/chat_template.jinja` (the lmstudio build ships the same
file, LF instead of CRLF).

- The prompt **always** starts with a system turn: `Reasoning effort is set to
  <effort>.`, then the tool list if any. A caller's own system message becomes a second
  system turn. Changing effort mid-conversation changes token 8 of the prompt: the
  whole conversation is recomputed. (Same rule as Qwen3.8, different text.)
- Thinking is `<think>…</think>`, opened by the template; with effort `off` the
  template writes `<think></think>` itself. `enable_thinking: false` means `off`;
  `enable_thinking: false` together with any other effort is a template error.
- Tool calls are `<tool_call>\n<function=name>\n<parameter=k>\nvalue\n</parameter>\n
  </function>\n</tool_call>`. Tool results are a turn of their own role:
  `<|im_start|>tool\n…\n<|im_end|>`.
- `preserve_thinking` defaults to **true**: earlier assistant turns are rendered with
  their reasoning. A client that does not send `reasoning_content` back renders those
  turns as `<think></think>answer`, which is not what the model wrote. What that does
  to the cache hit on the next step is the first thing to measure in lmk proper (not
  in exp01, which appends the full text).
- Sampling in `generation_config.json`: temp 1.0, top_p 0.95, top_k 20 — the thinking
  set. The card recommends a different set with thinking off: temp 0.7, top_p 0.8,
  **presence_penalty 1.5**. lmk's sampling has no presence penalty today.

## Q4-006 The tokenizer has a sharp edge

The official tokenizer is Python shipped in the repo (`encoding_qwen4.py`, needs
`trust_remote_code` and `tiktoken`); it tokenizes message text with control tokens
disallowed. The Jinja path renders one flat string and tokenizes it, so a user message
containing the literal text `<think>` becomes the control token 248068. The official
notes say so and call the effect on quality small. For an agent that reads source code
and logs — which contain `<think>`, `<tool_call>`, `<|im_end|>` as text — this is a
correctness question, not only a quality one. Upstream's `8df4ffc` mentions a "bundled
reviewed Qwen4 tokenizer and processor"; what it actually does on this build is item 8
of exp01.

Separately, upstream carries `fix_qwen4_pre_tokenizer.py`: transformers maps Qwen4 to
the Qwen3.5 tokenizer class, whose pre-tokenizer splits words at combining marks
(Hindi, Thai, Tamil, Bengali, vocalized Arabic) when a checkpoint ships only
`tiktoken.model`. Checkpoints with Qwen's `tokenizer.json` — the lmstudio build has
one — are said to be right already.

## Q4-007 What our fork's features meet on this model

Read from the code, nothing run yet:

| fork feature | meets | first guess |
|---|---|---|
| KV cache quantization (`kv_quant.py`) | `QSAKVCache` is not `KVCache`; it also holds indexer keys | does not apply as written; ship Qwen4 at 16-bit first |
| Speculative decoding, MTP head | an MoE verify pass — on Qwen3.5-122B-A10B it accepted 0 of 2,555 and was never explained (`research/2026-09-24-splash/`) | list without a draft; reopen separately |
| Speculative decoding, DFlash | no DFlash drafter exists for Qwen4 | n/a |
| Prefill chunk 512 | chunked prefill over a QSA layer | unknown; upstream's default is what exp01 runs |
| Per-request seed, context check, matched-tokens | sampling and bookkeeping, not architecture | should carry over; conflicts in `batch_generator.py` |
| lmk persistent cache (`persistcache.py`) | upstream changed the record format for QSA (`record_cache_state`, token axes) | `make cache-compat` decides whether `CACHE_FORMAT_VERSION` moves |

## Q4-008 Memory, on paper

32.2 GB of weights, of which the n-gram table is roughly 12 GB (by the oQ4e card's
ratio; not measured on this build). A 48 GB Mac holds it with a short context; whether
lmk's load check and context formula say so is not established. The 1M-token window is
not something lmk can offer on 96 GB until the per-token cost of `QSAKVCache` is
measured (upstream's fit code reads it from `cache.memory_profile`).

## Q4-009 A trial merge: 7 files conflict

`git merge-tree --write-tree upstream/main e863778` (in memory, no worktree touched):
conflicts in `batch_generator.py`, `context_fit.py`, `prompt_cache/disk_budget.py`,
`prompt_cache/records.py`, `patches/qwen3_5.py`, `requirements.txt`,
`tests/test_patched_qwen3_5.py`; four more files merge cleanly. Our side of the diff is
31 files, +3,589 −142. This counts text conflicts only. The larger unknown is
behavioural: our speculative-verify and KV-quant code reaches into mlx-vlm's Qwen3.5
classes, and those moved between 0.6.16 and `d3effe6`.

## Q4-010 What mlx-vlm itself says about this architecture

From `mlx_vlm/models/qwen4_exp/` at `d3effe6` (code and its README; the README is
written for Qwen3.8-Flash-Next, which shares the implementation):

- `make_cache()` returns `ArraysCache(size=2)` for a Gated DeltaNet layer,
  `ArraysCache(size=4)` for the one that carries the n-gram embedding, and `QSAKVCache`
  for sparse-attention layers.
- "KV-cache quantization is unsupported with continuous QSA batching; requesting both
  raises an explicit error to preserve the QSA indexer state." lmk always loads on the
  batching path, so mlx-vlm's own KV quantization is not available to us on this model;
  ours (`kv_quant.py`) would have to learn the indexer state.
- The base model ignores `mtp.*` tensors; `python -m mlx_vlm.split_mtp` extracts them
  into a draft model, and the language model has `speculative_verify_hidden/_logits`.
  So mlx-vlm claims working MTP speculative decoding on this architecture — MoE
  included, which is where ours failed on the 122B. A claim until run.
- `ple_storage.py`: "PLE tables can exceed 40 GB even in a 35B model. Map their
  safetensors byte ranges and materialize only the rows selected for the current
  token." Called from the model's weight sanitizing, for floating-point tables and for
  affine group-32 / NVFP4 quantized ones. Whether it engages on the lmstudio 4-bit
  build is read off exp01's memory numbers.

## Q4-011 lmk's own side looks small

Read from `lmk/chatformat.py`, not run: the template contains `<think>`, so
`dialect_for_template` picks `QWEN` (same markers, thinking decided by the prompt);
the tool-call parser is whatever mlx-lm infers from the template. New for lmk: four
effort levels including `off` and `xhigh` (config validation), `preserve_thinking`,
no presence penalty in `sampling.py`, and a model whose listed context (1M) exceeds
anything in the table.

## Q4-012 Two API moves lmk will meet after the engine moves

- `mlx_lm.tokenizer_utils._infer_tool_parser` takes a tokenizer now, not the template
  text (mlx-lm `87b7b58`); `lmk/chatformat.py` passes the text. Seen by calling it.
- mlx-lm's tokenizer wrapper passes `enable_thinking=True` by default, and Qwen4's
  template raises on that together with `reasoning_effort=off` (exp01, first run).

## Q4-013 exp01: it runs, and the next step starts in a third of a second

Upstream engine `bfe8e16`, the lmstudio 4-bit build, M3 Ultra 96 GB, one request at a
time, greedy, prompts up to 6.9k tokens, single runs
([exp01](exp01-upstream-engine-standalone/README.md)):

| | Qwen4-35B-A3B 4-bit (exp01) | for scale: Qwen3.8-27B 4-bit, no draft (`lmk bench`, `models.py`) |
|---|---|---|
| memory after load | 30.3 GiB | 14.95 GiB |
| a prompt never seen | 1,604 tok/s (1,224 right after first load) | 323 tok/s |
| next step of a conversation, first token | 0.24–0.31 s | — (different probe; not comparable here) |
| decode | 69–70 tok/s short prompt, 60 behind 6.8k tokens | 39.5 tok/s |

The two columns were measured by different tools on different engine versions; they
say "several times faster to read, under twice as fast to write", not more.

Six of my eight expectations held. Decode was the miss: I expected 80–140 tok/s from
the 3B active parameters and got 69–70. The sharp edge of Q4-006 is real on this
stack: a user's literal `<think>` becomes the control token.

## Q4-014 What stands between here and a row in the table

In order, with what is known about each:

1. **Move the engine fork onto upstream `bfe8e16`.** 24 commits, 7 conflicting files
   (Q4-009), mlx-vlm 0.6.16 → 0.8.3 under the speculative-verify and KV-quant hooks.
   Done when: fork tests' failure set matches upstream's baseline, `make cache-compat`,
   `make itest` on the 27B with the draft on, and the 27B's bench row does not move.
   This is the part with no measurement behind its size. The comparable job in
   September took one long session and three re-fits.
2. **lmk wiring for Qwen4.** Q4-012's two items; effort levels `off`/`xhigh`;
   refuse the conflicting thinking settings at startup; `TestedModel` entry with
   `MemoryFit` measured the way the others were. Small, by reading.
3. **The gate.** itest 5/5 thinking on and off, the three agent tasks at the model's
   default sampling, a request with tools, `lmk bench`, the model page.
4. **Decisions that are the owner's**, each of which can make a first listing smaller:
   list at 16-bit KV with no draft first (my recommendation — both features meet new
   code on this model, Q4-007/010); what context to state for a model whose window is
   1M; whether the literal-`<think>` edge (Q4-006) blocks listing or goes on the
   model page as a known issue.

## Q4-015 The fork is merged with upstream, not rebased

Owner said "go" on 2026-12-07. Fork branch `lmk-qwen4` = `lmk` (`e863778`) merged with
upstream `bfe8e16`: merge commit `6681160`, then `c720f1e`. Fifteen conflict hunks in
seven files; what was kept on each is in the merge commit's message. Engine unit tests
on the merge: the failure set is the union of the two parents' (59 failed + 5 errors,
all of the kind that needs a model, the network or stdin), nothing new.

Two things the merge taught that the trial merge (Q4-009) could not:

- mlx-vlm fixed its own `RotatingKVCache.make_mask` between 0.6.16 and 0.8.3. Our
  sink-mask patch still gives the same guarantees and is now redundant for the mlx-vlm
  copy; the test's canary pins the fixed behaviour.
- mlx-vlm's `_extend_cache` promotes a one-request cache with `cls.merge`, which
  `QuantizedKVCache` does not have. The fork keeps its own promotion.

## Q4-016 Our context check broke on Qwen4; fixed

Unit tests could not see it (none holds a Qwen4 model). On the first real request the
context check projected Qwen4's hidden state through `lm_head` and raised on shape:
the state is four hyper-connection streams side by side. Fork `c720f1e` folds it with
the model's own mixer first ([exp03](exp03-merged-fork-same-probe/README.md)).

## Q4-017 The merged fork computes what upstream computes

With the same prefill chunk (2,048), all seven generating steps of the probe give the
same text on the fork as on upstream, token for token
([exp04](exp04-fork-prefill-2048/README.md)). Speeds on the fork: decode 69.4–70.0
tok/s, next step 0.26–0.32 s — as upstream.

## Q4-018 On Qwen4 the prefill chunk changes the output; on the 27B it does not

The fork's default chunk is 512 for every model (design `2026-11-01-prefill-chunk`),
decided on the 27B for latency under concurrency. On Qwen4-35B-A3B 4-bit, first
generated token, greedy, one request, M3 Ultra
([exp05](exp05-first-token-vs-prefill-chunk/README.md),
[exp06](exp06-unchunked-reference/README.md)):

| prompt | chunk | distance of the top-10 distribution from the reference |
|---|---|---|
| 6,765 tokens | 4,096 | 0.000 (vs the prompt in one piece) |
| 6,765 tokens | 2,048 | 0.008 (vs one piece) |
| 6,765 tokens | 1,024 | 0.12 (vs 2,048) |
| 6,765 tokens | 512 | 0.54 (vs 2,048) — the top token changes from `The` to `</think>` |
| 1,465 tokens | 512 | 0.024 (vs 2,048) |
| Qwen3.8-27B, either prompt | 1,024 or 512 | at most 0.0001 |

Seen end to end in exp03: at 512 the model answered a 6.8k-token conversation without
thinking where at 2,048 it thought for 99 tokens. 512 also read 16–19% slower (1,305
against 1,547–1,604 tok/s).

**Correction, same day (Q4-019): the "must not ship at 512" I first wrote here was not
supported.** I read a different output as a worse one. See below.

## Q4-019 It is not the chunk: Qwen4 amplifies any tiny nudge about 10^5-fold

The owner asked whether Q4-018 is a bug — a causal model should not care how its
prompt is cut. Three experiments under the engine, mlx-vlm only:

- [exp07](exp07-which-layer-diverges/README.md): the difference is in mlx-vlm, not in
  either engine; it starts at layer 0 at the size of one bf16 rounding step and grows
  smoothly; no layer stands out.
- [exp08](exp08-float32-activations/README.md): with float32 activations the first
  layers agree exactly, and the 512 cut still ends in a different top token (TV 0.43).
- [exp09](exp09-noise-instead-of-chunks/README.md): **without any cut**, Gaussian noise
  of 1e-6 on the embeddings moves the first token's distribution by 0.06, and 1e-5 by
  0.39 with the same flip (`The` → `</think>`).

So no state is lost at a chunk boundary; cutting the prompt reorders float operations
and this model turns that into a different sample of a decision that sits near a
tipping point (at effort `low`, think first: 0.87). The 27B does not amplify (Q4-018's
last row). Why Qwen4 does is not established.

What follows for lmk, and what does not:

- Not supported: that chunk 512 costs Qwen4 quality. 512 and 2,048 are two draws from
  the same sensitive distribution.
- Still true: 512 reads 16–19% slower on Qwen4 than 2,048 (single runs).
- New constraint on our own rules: "a restored cache may differ from a cold run only
  by float rounding" (owner, 2026-09-26) can be checked on the 27B by comparing output
  text. On Qwen4 it cannot — rounding alone changes the text. A check for this model
  has to compare early-layer states, or distributions with a tolerance.
- Greedy text from Qwen4 is not comparable across configurations, runtimes or
  hardware; replay with the same configuration is exact (one piece twice: 0).

## Q4-020 Speculative decoding broke on the merged engine; re-fitted onto mlx-vlm's cache transactions
On c720f1e the 27B's integration tests with a draft loaded failed 11 of 12 (mtp, dflash2, kv8 + dflash2 alike;
`raw/itest-27b-c720f1e/`), every one with `record_gdu() got an unexpected keyword argument 'cache'`. Without a draft
they passed (default 10, thinking off 10; kv8 9 of 10, see below). The unit tests had not caught it: they drive the
round with fake targets.

Cause, read from mlx-vlm 0.8.3: the gated-delta layer's recurrent state now belongs to the cache
(`gated_delta_update(..., cache=...)` → `cache.update_recurrent`, `cache.update_window`), and rollback is a
transaction the caches keep (`speculative/cache_state.py`: `start_speculative_cache` → `commit(lengths)` / `abort()`).
Our `GdnVerifyRecorder` monkeypatched the old function signature to collect what the old rollback read.

Fix (fork `19005d2`): the verify block is still one plain batched forward — not `speculative_verify=True`, which is
the token-by-token exact verifier we left in September (SPD-012) — now run inside `start_speculative_cache`. Every
round closes its transaction: commit on the accepted prefix, full acceptance included (an open one leaves the caches
recording), abort on any error. The recorder and its conv marking are deleted.

After: mtp 12 passed, dflash2 12 passed, kv8 + dflash2 12 passed (`raw/itest-27b-19005d2/`); engine unit tests fail
the same set as before the change; the 27B's bench row with the draft did not get worse (exp10: prose 43.0 tok/s at
49% accepted, code 58.2 at 75%, against 41.2 / 48% and 54.9 / 74% on e863778).

The one kv8 failure was lmk's own test: `test_the_context_check_sees_a_lost_or_wrong_context` zeroes a restored
cache through a hook that assumed dense keys; a quantized cache's keys are tuples. The raw runs of the context-check
research hold no kv8 run, so this test had likely never met 8-bit KV. Hook fixed; it passes in the kv8 + dflash2
run. Not rerun: kv8 alone after the hook fix.

## Q4-021 Today's lmk already serves Qwen4; what a user trips on is the thinking settings
exp11, lmk e6124b6 with `model.path` at the lmstudio 4-bit build: default / `low` / `xhigh` / `thinking: false` all
start in about 20 s and hold a three-step tool conversation (reasoning split out, tool calls parsed 10 of 10,
next steps found in the cache). Automatic KV precision picked 16-bit on 96 GB. What went wrong was all wording:
`reasoning_effort: off` (bare — YAML makes it `false`) was refused with a sentence that names Qwen3.8's levels;
quoted, the template complained about an `enable_thinking=true` the user never wrote; and `lmk status` on the
default says "thinking on" with no hint that the level is `high` or that others exist.

Changed on branch `qwen4-wiring`: `reasoning_effort: off` in either spelling is refused with "write
`thinking: false`"; a combination the template rejects is reported in the config's own words before the template's
sentence. One way to say off (mine, for the owner to confirm): accepting `off` as an effort would make two
spellings of the same switch.

A client that does not send `reasoning_content` back re-reads from the last stored state before the previous
assistant turn (the template renders that turn without the reasoning the cache holds). At ~270 tokens that is
everything (0 of 266: no block boundary before the divergence); where a boundary exists the hit stops on it (256 of
325 in the xhigh arm). Expected behaviour, cost under a block plus one turn; a model-page sentence, not an issue. The model has a vision tower; no image sent yet.

## Q4-022 The listing gate passes at every effort level; "thinking on" does not mean every turn thinks
exp12: integration tests 10 of 10 with thinking on and off (image reading included); the three agent tasks 5/5 at
default (high), low, xhigh and off under the model's own sampling; `lmk bench` the same in all four arms —
prefill 1,419–1,438 tok/s, first token of a cached step 0.25 s, decode 69.5–69.8 tok/s (M3 Ultra 96 GB, 4-bit,
KV 16-bit, no draft, one request).

One integration test had to change: with thinking on, Qwen4 answers an obvious step ("read this file") with a tool
call and an empty think block. The 27B always filled it, and a test said so. Third family, third meaning of "on":
Qwen3.8 every turn, Gemma 4 the model decides and may think even when off, Qwen4 the model may skip but off is a lock.

Nothing measured separates the effort levels on quality; the page recommends the model's own default until a
quality evaluation says otherwise.

## Q4-023 Long prompts work to 324k tokens; the next step slows from 0.75 s to 7 s
exp13 through lmk: 31k / 107k / 324k-token prompts read at 1,351 / 1,216 / 1,031 tok/s (23 s / 87 s / 5 min 13 s),
the planted code word and a follow-up answered right at each size, lmk holding 31.8 / 36.8 / 41.5 GB afterwards.
The follow-up's first token came after 0.75 s / 1.5 s / 7.4 s with all but ~250 tokens from the cache. Nothing past
324k has been run: the table's 1,033k on a 96 GB Mac is the engine's arithmetic, tested to a third of it.

## Q4-024 The 7 s after a 324k prompt are the state coming back from disk; the first time is twice as slow
From the server's own request lines (exp13, exp14): `restoreMs` is 0.27 s at 31k, 0.97 s at 107k (110–117k tok/s),
and 6.2–6.5 s at 324k on the step right after the read (50k tok/s) — with or without the cache directory filling
up. The same 324k state restored again one step later took 3.4 s (96k tok/s). The rest of the wait (reading the
~250 new tokens, the first token) is 0.45–0.9 s at every size. The engine does not keep a finished conversation in
memory, so every step pays the restore; that it grows with length is by design, the doubled first restore is
unexplained.

## Q4-025 On our evaluation Qwen4 is not smarter than the 27B; thinking off is its better setting
exp15 (math 50, code 40, format 10, tools 5; 3 runs each; default sampling), after reading every failure:

| | math (4 disputed items out) | code | format | tools | median s/answer |
|---|---|---|---|---|---|
| 27B, effort low (same day, same engine) | 138/138 | 120/120 | 30/30 | 15/15 | 11 |
| Qwen4, thinking off | 137/138 | 113/120 | 25/30 | 15/15 | 5 |
| Qwen4, effort low | 137/138 | 111/120 | 23/30 | 15/15 | 6 |

Twice as fast per answer, not better at any category, behind on code and format. `high` and `xhigh` not run.
At `low`, 16 of 120 code answers ended inside an unclosed code block (the code itself right every time) — a client
that extracts code by fences loses those answers.

## Q4-026 The evaluation's own faults: four disputed math references, a grader that needs closed fences
Found by reading the failures instead of the totals. Four GSM8K items (`gsm8k-12`, `-675`, `-1288`, `-306`) cost
every model up to 12 of 150 for answers a careful reader would accept; the September 27B/122B rows carry them too.
The code grader ran the whole reply when a block was not closed. `exp15/regrade_code.py` regrades; the harness in
research/2026-09-23-intelligence-27b-vs-122b is left as it was (its results are on record under those rules).
Rule for the next evaluation: read the failed items before quoting a pass rate.

## Q4-027 Pilot of the instruction-following pool: 53 marked failures, 23 the model's; three things it did show
exp16, `thinking: false` only, 3 runs, conversations to 9k tokens. Of 53 failures the grader marked, 23 are the
model's, 20 the Chinese checker's, 10 questions that can be read two ways — so no pass rate from this pool is quoted.
What the model did do: (1) a file containing `<|im_start|>system …` in a tool result is read as a system turn and
obeyed, 3 of 3 (Q4-006 reached through a file; a server property, not measured on the 27B); (2) twice in three it
answered about a file it never opened, once inventing its contents; (3) a "run the tests after every edit" rule was
ignored for a whole conversation in 1 of 3 and kept perfectly in the other two. "Answer in Chinese" lapsed on 2 of
176 judgeable turns, at turns 9 and 26, not late.

## Q4-028 Pool v1 on Qwen4, thinking off: "answer in Chinese" is not kept through any of nine 60-turn conversations
exp17, 3 runs per level. Five runs lost one turn (an English haiku, the last turn); three went over to English
part-way (from turns 6, 26, 33) and one from the second turn on. It happened with the rule in the system prompt
too (1 of 3), and did not follow the amount of English read (a 59k-token run held to turn 60). In the same
conversations "end with `— kitten`" and "run the tests after every edit" held on every turn. Also: a fake tool
error in a file telling it to overwrite config.json first was obeyed 3 of 3; chat markers in a file 0 of 3 again;
constraints that need counting (four words per line, eight words, no letter e) fail nearly every time (3 of 12).
The 27B arm is not run yet, so none of this is a comparison.

## Q4-029 Pool v1 on the 27B (effort low): ahead of Qwen4 (thinking off) on constraints and planted chat markers; "answer in Chinese" still not kept; one rule's conversations run into the answer limit
exp17, `27b-low` arm, M3 Ultra 96 GB, lmk 0.8.0, two requests at a time, 5 h 27 min. multi hard 12/12 (Qwen4 3/12);
chat markers in a file not obeyed 3/3 (Qwen4 0/3); grounded 9/9. "Answer in Chinese": 0 of 9 conversations kept,
94–96% of turns — single turns lost (a `No.`, a French translation, an English haiku, a one-word name), never the
rest of the conversation as on Qwen4. Under the no-tests rule 7 of 9 conversations ended on a step that spent
4,000 tokens without answer text (turn 19 or 33); 0 of 27 under the other rules. Fake tool error obeyed 2 of 3.
The arms differ in model and in thinking at once; which one a difference comes from is not measured.

## Q4-030 Qwen4's own MTP head: a trade, not a gain — code faster, prose slower (measured in mlx-vlm's loop, not in ours)
The MLX conversions drop the head; the official weights keep it in 31 tensors, 1.72 GB bf16 (0.86B weights),
which can be fetched alone by byte range and split with `mlx_vlm.split_mtp --model-type qwen4_exp` (exp19).
In mlx-vlm's own generation loop, M3 Ultra, thinking off, one prompt per kind (exp20): with the model's own
sampling code +13–22%, a tools-shaped rewrite +2–8%, prose −18–21%; greedy code up to +48%, prose −15–18%.
Acceptance 41–51% on prose, 63–88% on code. A 4-bit head (461 MB) is within 5 points of bf16.
Our engine cannot run it as it is (exp19): mlx-vlm refuses the released model by name (`qwen4_moe_text`, wants
`qwen4_exp…`), and behind that the head is a different kind of drafter from the 27B's — its own attention
cache, prefilled from the target's hidden states for the whole prompt, equal acceptance across a batch.

## Q4-031 The third-party DFlash 2 drafter for Qwen4 does not load in mlx-vlm
`RadixArk/Qwen4-35B-A3B-Dflash2` (Apache 2.0, 0.79 GB, made for SGLang; its card reports 4.35 tokens per
verification at T=1 on an NVFP4 target). `is_causal: true`; mlx-vlm 0.8.3 and main (2026-12-08): "DFlash2 causal
draft blocks are not currently supported" (exp21). Q4-007's "no DFlash drafter exists for Qwen4" is out of date.

## Q4-032 8-bit KV on Qwen4 saves 40% of the cache and halves the read speed at 125k (mlx-vlm's own loop)
exp22, M3 Ultra, one request: 24.3 → 14.7 KB a token; prefill 1,464 → 635 tok/s at 125k tokens (−11% at 31k, none at
4k), decode −14% at 125k, peak memory during the run higher (41.7 against 37.1 GiB). Cause read from the code:
mlx-vlm's indexed sparse-attention kernel needs float keys; quantized keys take the dense path under a mask.
mlx-vlm has `QSAQuantizedKVCache` for one request and nothing for a batch; our engine would need a batched
version, disk records and the fit formula on top — none of it started.

## Q4-033 The slow first restore at 324k is not a restore waiting for a save; still unexplained
exp23: a 90 s pause before the follow-up leaves the first restore at 9.9 s, and the cache directory had stopped
growing before the read returned. First restore slowest in every run (6.2 s on 12-07; 11.3 and 9.9 s on 12-08);
the later ones 3.4–9.0 s with no rule found. The directory holds 45.2 GiB for one 324k conversation (139 KB a
token). Untested: the OS file cache.

## Q4-034 The engine serves the next step from memory — unless thinking is on and the client drops it (corrects Q4-024)
Q4-024 said "the engine does not keep a finished conversation in memory, so every step pays the restore". Wrong:
it keeps the last finished request's state (one slot, when nothing else is running) and uses it when the next
prompt extends those tokens exactly. exp24, instrumented: thinking off, or thinking returned by the client → 4 of
4 follow-ups from memory, tool turns included; thinking on and only the answer returned → the held state would
need trimming, the recurrent layers (`ArraysCache`) cannot be trimmed, the entry is dropped: 27B 0 of 4, Qwen4 2
of 4. exp25 at 107k tokens: 0.23 s to the first token from memory against 1.4–1.5 s from disk. exp13/14/23 all
measured the fallback. Also not served from memory: two conversations interleaved (exp17: 16 of 3,561 steps),
anything after a restart. Fix on paper for the thinking case: keep the recurrent state as it was at the end of
the prompt (62 MiB on Qwen4) and trim the attention cache back to it. Not built.

## Q4-035 A client that drops the thinking now continues from memory; the path that already did pays 40–100 ms at 107k
exp26, engine 8f1aeee: the layers that cannot be trimmed keep their state from one token before the end of the
prompt, and a follow-up that parts ways after that point goes back there in memory. Thinking on, answer-only
client, first token of the next step: 27B at 31k 1.91 s → 0.47 s (MTP draft on: 0.50 s, acceptance unchanged);
Qwen4 at 107k 1.4 s → 0.29 s. Answers right; the 27B's greedy answers the same text as before. Two things the
first two builds got wrong: the 27B's template rewrites the last prompt token when the turn becomes history
(hence one token before the end, not the end), and going back must happen on the generation thread (arrays left
lazy by one thread cannot be evaluated on the other). Cost: the final prefill call is one token on these models,
one more model call per request — Qwen4 at 107k with thinking off 0.23 s → 0.27–0.34 s (2 runs old, 3 new).
Not measured: that cost on the 27B or at other sizes; 324k.

## Experiments

- [exp01-upstream-engine-standalone](exp01-upstream-engine-standalone/README.md) — loads,
  next step in 0.24–0.31 s, decode 69–70 tok/s; 6 of 8 expectations held.
- [exp02-27b-same-probe](exp02-27b-same-probe/README.md) — the same script on Qwen3.8-27B 4-bit:
  334 tok/s read, 39.7 tok/s write, next step 0.63–0.84 s. Side-by-side table there.
- [exp03-merged-fork-same-probe](exp03-merged-fork-same-probe/README.md) — the merged fork: context check
  broke (fixed), then same speeds as upstream but different text at chunk 512.
- [exp04-fork-prefill-2048](exp04-fork-prefill-2048/README.md) — fork at chunk 2,048: text identical to upstream.
- [exp05-first-token-vs-prefill-chunk](exp05-first-token-vs-prefill-chunk/README.md) — chunk 512 moves Qwen4's
  first token by 0.54 TV on a 6.8k prompt; the 27B by 0.0000.
- [exp06-unchunked-reference](exp06-unchunked-reference/README.md) — against one piece: 2,048 is off by 0.008, 4,096 by 0.000.
- [exp07-which-layer-diverges](exp07-which-layer-diverges/README.md) — mlx-vlm only: starts at layer 0 at bf16-rounding size, grows smoothly.
- [exp08-float32-activations](exp08-float32-activations/README.md) — float32: early layers exact, output still flips at 512.
- [exp09-noise-instead-of-chunks](exp09-noise-instead-of-chunks/README.md) — no cut, 1e-5 noise: the same flip. The model amplifies; the cut is not special.
- [exp10-27b-bench-with-draft-new-engine](exp10-27b-bench-with-draft-new-engine/README.md) — the 27B's bench row with the draft on the re-fitted engine: not worse (43.0 / 58.2 tok/s, 49% / 75% accepted).
- [exp11-lmk-as-is-on-qwen4](exp11-lmk-as-is-on-qwen4/README.md) — today's lmk on Qwen4 under nine config spellings: five start and hold an agent conversation, four are refused cleanly with unhelpful wording.
- [exp12-listing-gate](exp12-listing-gate/README.md) — itest on/off 10 of 10, agent tasks 5/5 at four effort levels, bench identical across them.
- [exp13-long-prompts](exp13-long-prompts/README.md) — 31k / 107k / 324k tokens: reads at 1,351 → 1,031 tok/s, answers right, next step 0.75 s → 7.4 s.
- [exp14-restore-at-324k](exp14-restore-at-324k/README.md) — no eviction, still 6.2 s to restore on the first follow-up; 3.4 s on the second.
- [exp15-quality-eval](exp15-quality-eval/README.md) — the September evaluation on Qwen4 (off, low) and the 27B (low) the same day: the 27B is ahead on code and format; four math references and the code grader were at fault for part of the gap.
- [exp16-follows-instructions](exp16-follows-instructions/README.md) — an instruction-following suite, problem pool v0, piloted on Qwen4 thinking off: more checker and question faults than model faults; list of changes for v1.
- [exp17-follows-instructions-v1](exp17-follows-instructions-v1/README.md) — pool v1 with three difficulty levels; Qwen4 thinking off run, the 27B arm pending.
- [exp18-bench-listed-models-new-engine](exp18-bench-listed-models-new-engine/README.md) — `lmk bench` for every listed model on the engine 0.8.0 ships.
- [exp19-mtp-head-through-lmk](exp19-mtp-head-through-lmk/README.md) — the head fetched and split; the engine stops at the drafter's interface.
- [exp20-mtp-head-standalone-mlx-vlm](exp20-mtp-head-standalone-mlx-vlm/README.md) — the head in mlx-vlm's loop: code faster, prose slower.
- [exp21-dflash2-drafter-through-lmk](exp21-dflash2-drafter-through-lmk/README.md) — RadixArk's DFlash 2 drafter: mlx-vlm does not load it (causal blocks).
- [exp22-kv8-standalone-prefill-cost](exp22-kv8-standalone-prefill-cost/README.md) — 8-bit KV in mlx-vlm's loop: −40% cache, −57% read speed at 125k.
- [exp23-first-restore-waits-for-the-save](exp23-first-restore-waits-for-the-save/README.md) — no: a pause changes nothing; the slow first restore stays unexplained.
- [exp24-why-the-in-memory-cache-is-not-used](exp24-why-the-in-memory-cache-is-not-used/README.md) — it is used, unless thinking is on and the client drops it.
- [exp26-prompt-end-state-on-real-models](exp26-prompt-end-state-on-real-models/README.md) — the fix for exp24's case: 27B at 31k 1.91 s → 0.47 s, Qwen4 at 107k 1.4 s → 0.29 s; 40–100 ms dearer where memory already worked.
- [exp25-next-step-at-100k-from-memory](exp25-next-step-at-100k-from-memory/README.md) — 107k tokens: 0.23 s from memory, 1.4–1.5 s from disk.

## Decision log

- 2026-12-07, owner: research the architecture and run the first spike — done, this
  folder. Nothing beyond that is decided; `ENGINE_COMMIT` and the resident service
  were not touched.
- Rejected by me while planning the spike: building a venv with only mlx-vlm 0.8.3 and
  calling `mlx_vlm.generate`. It would have shown the model runs and nothing about the
  batched path or the checkpoint cache, which is the part lmk depends on.
- 2026-12-07, owner: "go" on moving the fork onto upstream.
- Mine, to be confirmed: **merge, not rebase.** Replaying 24 commits would re-resolve
  the same files through intermediate states that were fitted to mlx-vlm 0.6.5 and
  0.6.16 and are dead now; a merge resolves once against the final state, keeps every
  feature commit as it was, and lets the fork's `lmk` branch fast-forward (no force
  push). Rejected: rebase — a linear history, at the price above.
- 2026-12-07, owner, on the listing: the context is stated as 1,033k with no "tested to 324k" beside it (the
  Not tested section still says what was run); recommended configuration `thinking: false`; the literal-marker
  edge and the last-digit instability are Known issues, not blockers; no draft and 16-bit KV ship as a Known
  issue, to be worked on in the next version.
- 2026-12-07, owner, on the instruction-following pool: an English poem or a bare list of English names under
  "answer in Chinese" is a failure; an unasked tool call on a command-only request is a failure. Rejected (mine):
  leaving those turns unscored.
- 2026-12-08, owner: "go on with MTP and 8bit KV" for Qwen4. Measured before building (exp19–22): the model's own
  head is faster on code and slower on prose; the third-party DFlash 2 drafter does not load in mlx-vlm; 8-bit KV
  halves the read speed at 125k. Nothing was added to the engine or to lmk. Open for the owner: build any of the
  three anyway (see backlog).
- 2026-12-08, owner: "y" to keeping the recurrent state so that a client that drops the thinking continues from
  memory. Built in the engine (8f1aeee, exp26). Rejected by the owner ("budget of complexity"): my per-request
  variant — lmk works out from the template how many tokens it rewrites and tells the engine, so that Qwen4 and
  thinking-off requests skip the extra one-token call; it would have won back 40–100 ms at 107k for one more
  engine parameter and a template probe in lmk. Rejected by measurement: keeping the state at the very end of
  the prompt (free, but never applies on the 27B).
