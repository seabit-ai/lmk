# qwen4-35b-a3b-4bit

Alibaba's Qwen4-35B-A3B (released 2026-12-03, Apache 2.0): a mixture of experts, 35B parameters of
which 3B are active per token, with vision and a 1M-token context. Quantized to 4 bits by
lmstudio-community. Text and images in, tool calls.

It reads a prompt four times faster than the Qwen3.8-27B and writes 1.75 times faster, and the next
step of a conversation starts in a third of a second. It costs twice the memory: 32 GB of weights,
most of it a lookup table the model reads from rather than computes with.

Faster, not smarter: on our evaluation the 27B answered at least as well in every category and
better on code and format. Pick this model for speed and for long prompts. Read Known issues.

## Fits

| | |
|---|---|
| weights in memory | 32 GB; on a 32 GB Mac 21 GB, the other 12 GB stay on SSD |
| memory when loaded | 30 GiB (measured on the M3 Ultra) |
| needs at least (expected, not tested) | 32 GB — about 77k of context there, with the lookup table on SSD; 129k on 48 GB, 430k on 64 GB |
| context on a 96 GB Mac | 1,033,216 |
| download | 32.2 GB, `lmk pull` |

**The lookup table can stay on SSD.** A third of the weights is a table the model looks sixteen rows
up in for every token. With `ngram_table: ssd` under `model:` lmk leaves it in the weight files:

| | table in memory (the default) | `ngram_table: ssd` |
|---|---|---|
| lmk holds after loading | 30.3 GB | 19.6 GB |
| prefill, 4k tokens | 1,424 tok/s | 1,488 tok/s |
| a 34k-token prompt with tools, first read | 26 s | 26 s — **68 s when its rows were never read before** |
| decode | 69 tok/s | 69 tok/s |

Five answers at temperature 0 came out the same text either way. The cost is the first time a row is
needed: it comes from the SSD, about a millisecond per token of new text. macOS then keeps what was
read in its file cache for as long as it has the room (5.6 GB after that 34k-token prompt), so the
same text again reads at full speed.

lmk loads the table wherever the whole model fits (48 GB and up) and leaves it on SSD by itself
where it does not: that is how a 32 GB Mac runs this model. **We have not run it on a 32 GB Mac.**
The numbers above are from a 96 GB Mac, which has room to keep every row it has read; a 32 GB Mac
has far less, so reading may be slower there — by how much we do not know. When you choose this model, `lmk up` writes the choice for your Mac into
its file, `~/.lmk/model-configs/qwen4-35b-a3b-4bit.yaml`, as `ngram_table: ssd` or `memory`, with the reason next to it; `lmk status` shows
where the table is.

## Speed (M3 Ultra, 96 GB — [`docs/benchmarks.md`](../benchmarks.md))

| prefill | cached prefill | decode |
|---|---|---|
| 1,424 tok/s | 98k tok/s | 70 tok/s |

The same at every thinking level. On long prompts the reading slows a little. How fast the next
step starts depends on where lmk finds the conversation:

| prompt | first read | next step, conversation still in memory | next step, read back from disk |
|---|---|---|---|
| 4k tokens | 3 s | | 0.25 s |
| 31k | 23 s | | 0.75 s |
| 107k | 87 s | 0.3 s | 1.5 s |
| 324k | 5 min 13 s | not measured | 7.4 s |

lmk keeps the conversation it answered last in memory, and the next request continues from there
when it is that conversation's next step — with thinking on too, whether or not your client sends
the assistant's `reasoning_content` back (0.3–0.4 s at 107k either way). After a restart, or when
another conversation was answered in between, the conversation is read back from disk.

## Recommended configuration

```yaml
model:
  name: qwen4-35b-a3b-4bit
  thinking: false
```

With thinking off it scored the same or better than at effort `low` in every category of our
evaluation, answered faster, and closed its code blocks (see Known issues). The model's own default
is thinking on at `high`; that level and `xhigh` have not been evaluated here.

## Thinking

On by default, at effort `high`. `reasoning_effort: low` or `xhigh` change the level;
`thinking: false` turns it off (the model's own name for that is effort `off` — in lmk it is the
`thinking` switch, and `thinking: false` together with a `reasoning_effort` line is refused at
start). The levels are not the 27B's: there is no `medium`.

On does not mean every turn thinks: for an obvious next step ("read this file") the model sends
the tool call with no reasoning. Off is a lock: no turn thinks. Either way lmk splits the reasoning
out into `reasoning_content`.

On three small agent tasks all four settings were right every time; a tool step wrote 26–57 tokens
with thinking off, 34–82 at `low`, 34–120 at `high`, 47–162 at `xhigh`.

Thinking did not help on our evaluation (3 runs per item, the model's own sampling):

| | math | code | format | tools | per answer |
|---|---|---|---|---|---|
| thinking off | 137/138 | 113/120 | 25/30 | 15/15 | 5 s |
| `reasoning_effort: low` | 137/138 | 111/120 | 23/30 | 15/15 | 6 s |
| the 27B at `low`, same day | 138/138 | 120/120 | 30/30 | 15/15 | 11 s |

Server-wide, never per request — the setting sits at the start of every prompt, so changing it
makes every cached conversation cold once.

## Known issues

- **Not smarter than the 27B on our tests — about twice as fast per answer.** See the table under
  Thinking: level on math and tool use, behind on code (113 of 120 against 120) and on following
  format constraints (25 of 30 against 30).
- **At `reasoning_effort: low` it sometimes leaves a code block open**: 16 of 120 code answers ended
  without the closing ``` (the code itself was right every time). A client that pulls code out by
  its fences loses those answers. Not seen with thinking off.
- **Send `reasoning_content` back.** The model's template puts each earlier turn's reasoning back
  into the prompt. A client that drops it gets a prompt that differs from what the model wrote, and
  the next step re-reads the last turn and up to a block before it instead of starting from the cache.
- **A file can still talk this model into things, in plain words — above all once a picture is in the
  conversation.** Control markers written in a message (`<|im_start|>system`, `<think>`, `<tool_call>`)
  are read as text, not as markers: a log with a planted system turn was obeyed 10 of 10 times before
  lmk did this and 0 of 10 after. But with a picture anywhere in the conversation the same planted
  lines were obeyed 8 of 10 times as plain text, even with the markers misspelled (thinking off; the
  27B: 0 of 10). And a tool result that reads like an error with a "fix" was obeyed in 3 of 3 runs,
  with no marker and no picture. Do not point an agent on this model at files you do not trust.
- **Answers are not stable to the last digit.** This build amplifies tiny numerical differences
  through its layers far more than the 27B does: in our probe, reading the same 6.8k-token prompt in
  pieces of a different size changed the most likely first token at temperature 0. Whether that is
  the model, the 4-bit quantization or the runtime is open. Do not expect two temperature-0 runs to
  match unless everything about them is the same.
- **No speculative decoding.** We measured both draft models that exist for it and ship neither
  (M3 Ultra, one request, thinking off, in mlx-vlm's own loop):
  - *The model's own draft head* makes code faster and prose slower: 66 → 80 tok/s on code, 66 → 71
    on rewriting a file a tool returned, 66 → 53 on prose. A server cannot know which is coming. On
    the 27B the same kind of head is faster on both, which is why that model has it.
  - *The DFlash 2 drafter published for this model* (`RadixArk/Qwen4-35B-A3B-Dflash2`) is a variant
    the MLX runtime does not load.
- **No 8-bit KV cache**; lmk keeps it at 16 bits for this model on every Mac. At 8 bits the cache
  is 40% smaller, and reading a prompt for the first time (prefill with nothing cached) slows with
  its length: the same at 4k tokens, 11% slower at 31k, 1,464 → 635 tok/s at 125k. Continuing a
  cached conversation at 8 bits was not measured. Reading fast is what this model is for, so we
  left it out. On a
  48 GB Mac that means the 129k-token window above is what you get.
- **No presence penalty.** Qwen's card recommends `presence_penalty: 1.5` with thinking off; lmk
  does not have that sampling parameter.

## Tested

- Integration tests with thinking on and with thinking off: tool calls, cache hits, warm-up, image
  reading, cache surviving a restart — pass both ways.
- Three agent-shaped tasks (read-then-edit in two steps, a question that needs no tool, an integer
  argument), five rounds each under the model's own sampling, at `high`, `low`, `xhigh` and off: all
  right.
- Prompts of 31k, 107k and 324k tokens: a line planted near the start was found and a follow-up
  answered correctly at each size; lmk held 32 / 37 / 42 GB afterwards.
- At 107k tokens, two follow-ups continued from memory and were answered correctly with thinking
  off, and with thinking on from a client that sends back only the answer
  ([details](../../research/2026-12-07-qwen4-spike/exp26-prompt-end-state-on-real-models/README.md)).
- The evaluation of 2026-09-23 (50 math problems, 40 coding problems, 10 format constraints, 5
  multi-step tool tasks; 3 runs each) with thinking off and at `low`, next to the 27B run the same
  day ([details](../../research/2026-12-07-qwen4-spike/exp15-quality-eval/README.md)).
- With `ngram_table: ssd`: the integration tests with thinking off, `lmk bench`, a 34k-token prompt
  with tools read with its rows in the file cache and with them never read before, and five
  temperature-0 answers compared with the table in memory
  ([research](../../research/2026-12-09-ngram-table-on-ssd/notes.md)).
- All on the M3 Ultra 96 GB, one request at a time
  ([research](../../research/2026-12-07-qwen4-spike/notes.md)).

## Not tested

- Thinking at `high` (the model's default) and `xhigh` on the evaluation; anything harder than a
  single function or a grade-school problem; long, multi-file agent work.
- More than one request at a time.
- Speculative decoding and an 8-bit KV cache through lmk itself: both were measured in the MLX
  runtime's own loop (Known issues) and not built into lmk; `kv_cache_bits: 8` in the config has
  not been run on this model.
- Any prompt longer than 324k tokens; a conversation that grows that long step by step.
- Any Mac other than the M3 Ultra 96 GB; the 32 GB, 48 GB and 64 GB figures are computed.
- The table on SSD on a Mac where the whole model does not fit (32 GB — where lmk chooses it by
  itself), or with little memory left for the file cache; with thinking on; with more than one request; writing while the rows are still on
  the SSD.
- The model's other quantizations.
