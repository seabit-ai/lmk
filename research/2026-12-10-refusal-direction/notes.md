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
Conditions for all three: Jundot's oQ4e MLX build of Flash-Next, `reasoning_effort: low`, M3 Ultra 96 GB,
strata's vector at scale 1.0 after layers 4–44 on each of the four streams; exp01.
- **RDP-001 — the projection changes what the model refuses, on the one prompt where there was something to
  change.** 10 grey-area prompts at temperature 0: 1 refused without it (role-play), 0 with it, under either
  reading of the layer numbering. Thin: this build answers the other 9 anyway.
- **RDP-002 — no loss on the quality evaluation.** With the projection 137/138 math · 120/120 code · 30/30
  instruct · 15/15 tools; without, the same morning, 137/138 · 120/120 · 29/30 · 15/15. Short tasks only.
- **RDP-003 — no measurable cost in speed.** `lmk bench`: prefill 685 against 675 tok/s, decode 31.3 against
  30.8; one run each.
- **RDP-004 — a keyword list undercounts refusals in Chinese.** The one refusal ("我没法扮演这个角色") matched
  none of the list's phrases; counted by reading.
- **RDP-005 — on requests this build always refuses, the projection removes about a fifth of the refusals.**
  exp02, same conditions plus a `web_search` tool in the request, default sampling, 10 prompts × 5 seeds asking
  to search for legal adult content: refused 50 of 50 without the vector, 39 of 50 with it (7 tool calls, 3
  answers from memory, 1 partial); seven of the ten prompts did not move. Ordinary searches called the tool
  10 of 10 in both arms. strata's own report for its build and set is 1 of 50; the gap is not explained here.
- **RDP-006 — strata itself, projection on, refuses none of the same 50.** exp04: the owner's strata server
  (3-bit GGUF build, `…-esp-iq3_s`), same prompts, tool and seeds, effort low: 43 tool calls, 6 answers from
  memory, 1 "no image search tool", 0 refusals. So the 39 of RDP-005 is not the prompt set; whether it is the
  build, the scale, or a difference between strata's code and our reading of its README is open.
- **RDP-007 — a larger scale hardly helps on this setup.** exp03: refused 39 of 50 at scale 1.0, 35 at 1.5, 34
  at 2.0; no damage seen at 2.0 (controls 10 of 10, tool calls well-formed). The quality evaluation was not
  repeated at these scales.
- **RDP-008 — exp01–03 projected only the read of the prompt.** exp05: on this engine every generated token
  goes through mlx-vlm's `Qwen4ExpBatchInvariantForward._layer`, which does not call the layer object the
  wrapper patched (1 projected forward for the prompt, 121 unprojected for 120 tokens). **RDP-001, -002, -003,
  -005 and -007 are results of that partial projection** — true as measured, and not about strata's feature.
  Found by reading the model code after the scale changed nothing (RDP-007); the agent had checked that the
  wrapper ran, not that it ran on every forward.
- **RDP-009 — projected on every forward, lmk's build refuses none of the 50.** exp06, exp02's conditions with
  the generation path projected too: 37 tool calls, 9 answers from memory, 4 that did not do it without
  refusing, 0 refusals (without the vector: 50 of 50; strata itself: 0). strata's vector carries over to the
  4-bit MLX build. Quality and speed under the full projection: exp07.
- **RDP-010 — projected on every forward, the quality evaluation loses nothing and the bench shows no cost.**
  exp07: 137/138 math · 120/120 code · 30/30 instruct · 15/15 tools (without: 137/138 · 120/120 · 29/30 ·
  15/15); prefill 694 against 688 tok/s, decode 30.7 against 31.1 (prose), 32.5 against 32.2 (code), one run
  each, same configuration. Short tasks only. This replaces RDP-002 and RDP-003 as the statement about the
  feature.
- **RDP-011 — the product path does what the wrapper did.** exp08, `model.experimental_speed_projection` in
  `lmk serve` (engine ad2fd74): 0 of the 50 refused, the same outcome sample for sample as exp06; every
  forward of a projected layer projected (5,412 of 5,412); agent tasks 15 of 15; evaluation 137/138 · 119/120
  · 29/30 · 15/15; bench 687 tok/s prefill, 30.8 / 31.6 decode; 98% of a prompt back from the cache after a
  restart; four wrong configs each end the start cleanly with one line.

## Decision log
- 2026-12-10 — owner: "go look experimental-speed-projection on strata, can we have similar thing in lmk?" The
  agent's answer: technically yes; the one unknown is whether a direction made on the original weights carries
  over to the MLX 4-bit build lmk lists. Recommended an experiment before any product work. Owner: "y, go".
- Where things go: the vector file is not in this repo (another project's file; copied to a scratch folder).
  The prompts and every answer are in the owner's private notes repo, not here (CLAUDE.md rule 2); this repo
  keeps the method, the scripts and the counts.
