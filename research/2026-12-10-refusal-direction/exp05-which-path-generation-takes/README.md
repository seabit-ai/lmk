# exp05 — does generation go through the layer call the wrapper patches?

## Purpose
exp02–04: the wrapper's projection removes 11–16 refusals of 50 at any scale, strata's removes all 50, and
doubling the scale damages nothing. Reading mlx-vlm's `qwen4_exp/language.py` shows a second forward path,
`Qwen4ExpBatchInvariantForward._layer`, that runs a layer's parts without calling the layer — the call
`serve_projected.py` patches. If lmk generates through that path, exp01–03 projected only part of the work.

## Method
`serve_counting.py`: exp01's wrapper (scale 1.0, layers 4–44 counted from 0) plus two counters, taken at the
first projected layer: forwards through the patched `Qwen4ExpDecoderLayer.__call__` (projected) and forwards
through `Qwen4ExpBatchInvariantForward._layer` (not projected), each split by one token / more than one.
One request, an ordinary question, no tools, `max_tokens` 120; then the counters from the server's log.
Same model, build, machine, effort low.

## Expectations (written before the run)
1. Some forwards go through `_layer`, unprojected. 65%.
2. If so: the one-token forwards (generation) are the unprojected ones and the multi-token forwards (reading
   the prompt) the projected ones. 50%.

## Run
`./run.sh <private folder> <vector.gguf>`

## Result (2026-12-10 13:15–13:16, lmk 67698ed, engine d0fd05d)

| forwards, counted at the first projected layer | through the patched layer call (projected) | through `_layer` (not projected) |
|---|---|---|
| more than one token | 1 — the 50-token prompt | 0 |
| one token | 0 | 122 — 1 while loading, 121 for a 120-token answer |

Both expectations held. **Every generated token of exp01, exp02 and exp03 was computed without the
projection**; only the read of the prompt had it. So those experiments measured "projection while reading
the prompt, none while writing", not strata's feature:
- exp01 part 2's "nothing lost, no cost in speed" (RDP-002, RDP-003) is true of that partial projection only;
- exp02/03's 39 · 35 · 34 refusals of 50 are that partial projection's;
- that the count moved at all says the read of the prompt alone carries some of the effect.
Not covered: a prompt longer than one prefill block, two requests at once, speculative decoding on — which
path those take was not counted.
