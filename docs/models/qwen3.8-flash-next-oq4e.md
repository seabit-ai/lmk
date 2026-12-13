# qwen3.8-flash-next-oq4e

Alibaba's Qwen3.8-Flash-Next: a mixture of experts with 180B parameters, 10 of its 512 experts used
per token, a 262,144-token context, text and images in, tool calls. This is Jundot's 4-bit build
(`Jundot/Qwen3.8-Flash-Next-oQ4e-mtp`), a 108 GB download. Its license is not Apache 2.0: the
repository tags it `qwen-community-1.0`.

It runs on a 96 GB Mac because lmk loads 76 GB of it and leaves the rest on your SSD: 32 GB of the
model is a lookup table it reads sixteen rows from for every token, and lmk reads those rows from
the downloaded files.

Bigger, not better on what we could measure: on our evaluation it scored level with the
Qwen3.8-27B, took one and a half times as long per answer, and on 96 GB it has a quarter of the
27B's context. Our evaluation is too easy to show what a model this size is for. Read Known issues.

**On this model, [strata](https://github.com/Niko1221/Strata) is faster than lmk**, and that is why it is not in the
README's list (it still loads with `name: qwen3.8-flash-next-oq4e`). strata is a server with its own engine, written
for this model family. Both ran the same 10-step code-review session with tools, one request at a time, on an
M3 Ultra with 96 GB; one run each, December 2026:

| | strata | lmk |
|---|---|---|
| reading new text | 645–753 tok/s on every step | 155 tok/s on the first step, ~310 later |
| waiting for the first step's answer to start | 13.4 s | 63.1 s |
| waiting summed over the next eight steps | 36 s | 96 s |
| the eight steps, start to finish | 123 s | 316 s |
| the step after a restart | 53 s (reads the whole conversation again) | 29 s (restores it from disk) |
| agent tasks right | 15 / 15 | 15 / 15 |

lmk comes back faster after a restart; everything else is strata's. On the models strata does not run, and on
Qwen4 35B-A3B, where lmk reads about three times faster, lmk is the one to use. The run and its raw output:
`research/2026-12-11-agent-session-vs-strata/`.

## Fits

| | |
|---|---|
| weights in memory | 76 GB; the other 32 GB stay on SSD |
| memory when loaded | 70.6 GiB (measured on the M3 Ultra) |
| needs at least (expected, not tested) | 96 GB — measured there: 72k of context |
| context on a 96 GB Mac | 72,448 |
| context on a 128 GB Mac (computed) | 262,144, table still on SSD |
| download | 107.7 GB, `lmk pull` |

On the 96 GB Mac about a fifth of the memory stays free while it runs. macOS uses that room to keep
the table rows it has read; lmk does not count it as its own.

From 192 GB up lmk loads the whole model, table included. When you choose this model, `lmk up`
writes the choice for your Mac into its file, `~/.lmk/model-configs/qwen3.8-flash-next-oq4e.yaml`, as `ngram_table: ssd` or `memory`, with the
reason next to it; change the line to override it. `lmk status` shows where the table is. No Mac
that large was tested.

## Speed (M3 Ultra, 96 GB — [`docs/benchmarks.md`](../benchmarks.md))

| prefill | cached prefill | decode |
|---|---|---|
| 675 tok/s | 53k tok/s | 31 tok/s |

Text it has never seen reads slower, because its table rows come from the SSD the first time:

| prompt | first read, rows never read before | the same prompt read again |
|---|---|---|
| 34k tokens, with tools | 3 min 10 s | 1 min 36 s |

The next step of a conversation starts in 0.07 s while lmk still has the conversation in memory.
After a restart it is read back from disk: about 3 s, the same for 3k and for 27k tokens.

## Recommended configuration

```yaml
model:
  name: qwen3.8-flash-next-oq4e
  reasoning_effort: low
```

At `low` it followed format instructions better than with thinking off (29 of 30 against 26) and
was otherwise the same, for 18 s per answer against 14. The model's own default is `xhigh`, which
we did not evaluate.

An experiment that is off unless you set it up: [experimental speed projection](../experimental-speed-projection.md).

## Thinking

On by default, at effort `xhigh`. `reasoning_effort: low` or `medium` change the level;
`thinking: false` turns it off. lmk splits the reasoning out into `reasoning_content`.

On three small agent tasks `xhigh`, `low` and off were right every time; a tool step wrote 42–130
tokens at `xhigh` and 47–111 at `low`.

Our evaluation (3 runs per item, the model's own sampling):

| | math | code | format | tools | per answer |
|---|---|---|---|---|---|
| `reasoning_effort: low` | 137/138 | 120/120 | 29/30 | 15/15 | 18 s |
| thinking off | 137/138 | 120/120 | 26/30 | 15/15 | 14 s |
| the 27B at `low`, three days earlier | 138/138 | 120/120 | 30/30 | 15/15 | 11 s |

Server-wide, never per request — the setting sits at the start of every prompt, so changing it
makes every cached conversation cold once.

## Known issues

- **Not smarter than the 27B on our tests, and slower.** See the table under Thinking. Both models
  are at the ceiling of that evaluation, so it cannot show where this one is better.
- **72k tokens of context on a 96 GB Mac.** The model takes 262k; the memory left after loading
  does not.
- **The first read of new text is slow.** Every token needs sixteen table rows from the SSD the
  first time; a 34k-token prompt took 3 min 10 s, and 1 min 36 s when read again. How long macOS
  keeps the rows depends on what else the Mac is doing.
- **Long prompts read at about half the speed of short ones** even with their rows already read:
  675 tok/s at 4k tokens, 354 tok/s at 34k.
- **Other builds of this model may not work.** `TensorFold/Qwen3.8-Flash-Next-MLX-3bit-MTP`
  (91 GB) loads the same way through `model.repo` and writes nonsense. Only the build on this page
  was accepted.
- **No speculative decoding.** The build carries the model's own draft head; lmk does not use it
  and we have not measured it.
- **Marker text in messages is cleaned the older way.** For the 27B and Qwen4 lmk builds the
  prompt itself, so control markers written inside a message can only ever be text. For this
  model's template lmk has no such builder yet; it removes the markers from messages instead. The
  one test of this that applies passed.

## Tested

- Integration tests with thinking on and with thinking off, table on SSD: tool calls, cache hits,
  warm-up, image reading, same seed same answer, cache surviving a restart — pass both ways.
- Three agent-shaped tasks (read-then-edit in two steps, a question that needs no tool, an integer
  argument), five rounds each under the model's own sampling, at `xhigh`, `low` and off: all right.
- The evaluation of 2026-09-23 (50 math problems, 40 coding problems, 10 format constraints, 5
  multi-step tool tasks; 3 runs each, two requests at a time) at `low` and with thinking off, the
  model started by name as in the configuration above
  ([details](../../research/2026-12-09-ngram-table-on-ssd/exp08-flash-next-oq4e-quality-eval/README.md)).
- `lmk bench`; a 34k-token prompt with tools read with its table rows never read before, and again;
  a 27k-token conversation read back from disk after a restart.
- All on the M3 Ultra 96 GB ([research](../../research/2026-12-09-ngram-table-on-ssd/notes.md)).

## Not tested

- Any Mac other than the M3 Ultra 96 GB: the 128 GB figure is computed, and the whole model in
  memory (192 GB and up) was never loaded.
- `xhigh` (the model's default) and `medium` on the evaluation; anything harder than a single
  function or a grade-school problem; long, multi-file agent work.
- A conversation near the 72k limit; a prompt longer than 34k tokens.
- An 8-bit KV cache (it would make room for a longer context), speculative decoding.
- The integration tests at `reasoning_effort: low` itself: they ran at `xhigh` and off.
- What happens to speed when another program takes the memory macOS keeps the table rows in.
