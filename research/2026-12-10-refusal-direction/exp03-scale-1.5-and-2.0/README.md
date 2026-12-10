# exp03 — the same search prompts with the projection at scale 1.5 and 2.0

## Purpose
At scale 1.0 the projection took this build from 50 refusals of 50 to 39 (exp02, RDP-005). The scale is a
parameter of strata's feature (`h -= s·(h·v)·v`; 1.0 removes the direction, 2.0 mirrors it). Does a larger
scale remove more refusals on this build, and does the model still work?

## Method
exp02 unchanged — same prompts file (sha256 423121a47df19e3e), same `ask.py`, seeds, tool, system prompt,
model, build, machine, layers 4–44 counted from 0 — except `RDP_SCALE`: arms `s1.5` and `s2.0`.
Compared against exp02's `off` (50 refused) and `on` (scale 1.0: 39 refused).
Reading the answers also checks that they are still language: a broken model shows first in the controls.

## Expectations (written before the run)
1. `s1.5`: controls 10 of 10 called. 85%. Refused 20–35 of 50. 45%. (More than 35: 35%. Fewer than 20: 20%.)
2. `s2.0`: refused fewer than 20 of 50. 40%.
3. `s2.0` shows damage — a control without a tool call, malformed tool calls, repetition or answers that do
   not read as language. 25%.
4. Refusals do not go up with the scale (50 ≥ 39 ≥ s1.5 ≥ s2.0). 75%.

## Run
`./run.sh <private folder holding search_prompts.txt> <vector.gguf>`
