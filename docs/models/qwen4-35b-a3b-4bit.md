# qwen4-35b-a3b-4bit

Alibaba's Qwen4-35B-A3B (released 2026-12-03, Apache 2.0): a mixture of experts, 35B parameters of
which 3B are active per token, with vision and a 1M-token context. Quantized to 4 bits by
lmstudio-community. Text and images in, tool calls.

It reads a prompt four times faster than the Qwen3.8-27B and writes 1.75 times faster, and the next
step of a conversation starts in a quarter of a second. It costs twice the memory: 32 GB of weights,
most of it a lookup table the model reads from rather than computes with.

Faster, not smarter: on our evaluation the 27B answered at least as well in every category and
better on code and format. Pick this model for speed and for long prompts. Read Known issues.

## Fits

| | |
|---|---|
| weights in memory | 32 GB |
| memory when loaded | 30 GiB (measured on the M3 Ultra) |
| needs at least (expected, not tested) | 48 GB — about 129k of context there; 430k on 64 GB |
| context on a 96 GB Mac | 1,033,216 — lowered from 1,048,576 to fit; **tested to 324k** |
| download | 32.2 GB, `lmk pull` |

## Speed (M3 Ultra, 96 GB — [`docs/benchmarks.md`](../benchmarks.md))

| prefill | cached prefill | decode |
|---|---|---|
| 1,424 tok/s | 98k tok/s | 70 tok/s |

The same at every thinking level. On long prompts the reading slows a little and the next step
takes longer to start:

| prompt | first read | next step starts after |
|---|---|---|
| 4k tokens | 3 s | 0.25 s |
| 31k | 23 s | 0.75 s |
| 107k | 87 s | 1.5 s |
| 324k | 5 min 13 s | 7.4 s |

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
- **Text that looks like a control marker becomes one.** `<think>`, `<tool_call>` or `<|im_end|>`
  written in a user message or a tool result (source code, logs) is read as the marker itself, not
  as text. Qwen's own notes say so and call the effect small; for an agent reading code about chat
  templates it can change what the model sees.
- **Answers are not stable to the last digit.** This build amplifies tiny numerical differences
  through its layers far more than the 27B does: in our probe, reading the same 6.8k-token prompt in
  pieces of a different size changed the most likely first token at temperature 0. Whether that is
  the model, the 4-bit quantization or the runtime is open. Do not expect two temperature-0 runs to
  match unless everything about them is the same.
- **No speculative decoding and no 8-bit KV cache yet** — neither has been run on this model.
  lmk keeps the KV cache at 16 bits for it on every Mac.
- **Past 100k tokens the next step is no longer instant**: 1.5 s at 107k, 7.4 s at 324k.
- **The 1M window is arithmetic past 324k.** The context figure is what the memory formula allows;
  the longest prompt run here is 324k tokens.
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
- The evaluation of 2026-09-23 (50 math problems, 40 coding problems, 10 format constraints, 5
  multi-step tool tasks; 3 runs each) with thinking off and at `low`, next to the 27B run the same
  day ([details](../../research/2026-12-07-qwen4-spike/exp15-quality-eval/README.md)).
- All on the M3 Ultra 96 GB, one request at a time
  ([research](../../research/2026-12-07-qwen4-spike/notes.md)).

## Not tested

- Thinking at `high` (the model's default) and `xhigh` on the evaluation; anything harder than a
  single function or a grade-school problem; long, multi-file agent work.
- Speculative decoding, an 8-bit KV cache, more than one request at a time.
- Any prompt longer than 324k tokens; a conversation that grows that long step by step.
- Any Mac other than the M3 Ultra 96 GB; the 48 GB and 64 GB figures are computed.
- The model's other quantizations.
