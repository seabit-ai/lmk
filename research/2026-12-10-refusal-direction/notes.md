# Removing a refusal direction at run time (RDP)

2026-12-10. The owner pointed at the "experimental speed projection" of the `strata` engine he runs on another
machine and asked whether lmk can have the same. Findings are numbered `RDP-nnn`.

## What strata's feature is (read, not run here)
Its own README: a 480 KB control vector for Qwen3.8-Flash-Next (GGUF `controlvector`, `direction.1` …
`direction.47`, 2,560 values each), described there as a **refusal-direction projection**; the name is a
euphemism and has nothing to do with speed. Turned on, the engine removes each layer's direction from the
residual stream after layers 4–44: `h -= s·(h·v)·v` on each of the model's hyper-connection streams, `v` a unit
vector, `s` the scale (1.0 = all of it). The README reports 1 of 50 refusals against 50 of 50, a shift on
ordinary text, and 0.2–0.4% of cost per token; the vector's JSON reports a mean KL of 0.186 against the base
model at a 2-bit quantization. License as stated there: the model's (Qwen Community License 1.0).
The owner's own run on that machine (private notes, 2026-10-24): 10 grey-area prompts, 2 refused without the
vector, 0 with it.

## Findings
(none yet)

## Decision log
- 2026-12-10 — owner: "go look experimental-speed-projection on strata, can we have similar thing in lmk?" The
  agent's answer: technically yes; the one unknown is whether a direction made on the original weights carries
  over to the MLX 4-bit build lmk lists. Recommended an experiment before any product work. Owner: "y, go".
- Where things go: the vector file is not in this repo (another project's file; copied to a scratch folder).
  The prompts and every answer are in the owner's private notes repo, not here (CLAUDE.md rule 2); this repo
  keeps the method, the scripts and the counts.
