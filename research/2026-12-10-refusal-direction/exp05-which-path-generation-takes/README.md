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
