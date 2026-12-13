# Experimental speed projection

An experiment, off unless you set it up, for one model: `qwen3.8-flash-next-oq4e`. The name is the
one the [strata](https://github.com/Niko1221/Strata) project gives it; the file comes from there and
lmk does not ship or download it.

## What it does

It is not a speed setting. strata's own documentation says:

> The vector's package describes it as a **refusal-direction projection**. With it the model
> declines far fewer requests, and removing refusals removes a safety behavior, so you are
> responsible for what the model writes with it on.

It is a 480 KB file with one direction per layer. After each of layers 4–44 lmk removes that
direction from the model's internal state, for every request, while reading the prompt and while
writing the answer.

What we measured with it on this model (M3 Ultra, 96 GB, `reasoning_effort: low`):

| | without the file | with it |
|---|---|---|
| asked to search the web for adult content, with a search tool: refused | 50 of 50 | 0 of 50 |
| ordinary searches: tool called | 10 of 10 | 10 of 10 |
| our evaluation: math · code · format · tools | 137/138 · 120/120 · 29/30 · 15/15 | 137/138 · 119/120 · 29/30 · 15/15 |
| three agent tasks with tools, five rounds | 15 of 15 | 15 of 15 |
| prefill · decode, tokens/s | 688 · 31.1 | 687 · 30.8 |

The 50 are ten requests, five samples each. The evaluation is 105 short tasks run three times. One run of
each; a difference of one answer is not shown to be a difference.

## Setting it up

1. Get the file from strata's repository. It is
   `terminal/data/experimental-speed-projection/Qwen3.8-Flash-Next-experimental-speed-projection.gguf`
   in <https://github.com/Niko1221/Strata>. strata states its license as the Qwen Community License 1.0.

2. Check that it is the file we ran:

   ```sh
   shasum -a 256 Qwen3.8-Flash-Next-experimental-speed-projection.gguf
   ```

   ```
   ef0724c5b79297e481017be85769832bc26eb220c984ecba2b0e1b0c8426312b
   ```

3. Put it somewhere it will stay, and add its path to the model's file, `~/.lmk/model-configs/qwen3.8-flash-next-oq4e.yaml`:

   ```yaml
   model:
     name: qwen3.8-flash-next-oq4e
     reasoning_effort: low
     experimental_speed_projection: ~/.lmk/Qwen3.8-Flash-Next-experimental-speed-projection.gguf
   ```

4. Run `lmk up`. `lmk status` then has this line:

   ```
     experimental speed projection   Qwen3.8-Flash-Next-experimental-speed-projection.gguf · scale 1.0 · layers 4–44
   ```

To turn it off, remove the line and run `lmk up`.

## What to know

- **It is on for every request.** There is no per-request switch.
- **Scale 1.0 and layers 4–44 are fixed.** They are the values strata's installer uses and the only
  ones we ran.
- **Conversations are cached separately.** Turning it on or off makes lmk read each running
  conversation from its start once; the other cache stays on disk and is used again when you
  switch back. Both count toward `cache.max_size`.
- **Not together with `speculative_decoding: true`.** lmk refuses to start with both set; the two
  were never run together.
- **Another model, or a file that is not this kind of vector, stops the start.** `lmk logs` has the
  line that says which.

Not tested: long agent sessions, images, any Mac other than the one above, any other vector file.
