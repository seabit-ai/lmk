# Experimental speed projection

2026-12-10. Design dialogue with the owner; evidence in `research/2026-12-10-refusal-direction/` (`RDP-nnn`).
Status of each point: **decided** / **open**. A ruling here is not a go to implement.

## What it is
The `strata` engine (MIT, public) ships a 480 KB control vector for Qwen3.8-Flash-Next under the name
"experimental speed projection". Its own package describes it as a refusal-direction projection: after layers
4–44 the engine removes one direction from each of the model's streams, and the model declines far fewer
requests. Measured on lmk's listed build of the model with a wrapper outside the product: 50 refusals of 50
without it, 0 with it (RDP-009); the quality evaluation and `lmk bench` unchanged (RDP-010). The public file
and the one measured are the same bytes (sha256 `ef0724c5…`).

## 1. Who gets the file — decided (owner, 2026-12-10)
**The user does, by hand, following a page in lmk's docs** that says where the file is in strata's repository
and how to set it up in lmk. The owner: "these steps don't need to be low friction, it's a hacking anyway."

Rejected:
- *lmk downloads it with a command of its own, checking the sha256* (the agent's recommendation). Rejected by
  the owner: this is a hack, not a feature to smooth; a page is enough.
- *lmk ships the file.* Another project's file under another license (Qwen Community License 1.0), and lmk
  would be making the choice for the user.

## 2. The name — decided (owner, 2026-12-10)
**The same nickname strata uses: "experimental speed projection".**

Rejected: *a name that says what it does, e.g. `refusal_projection`* (the agent's recommendation, from this
repo's rule that user-facing words say what happens). The ruling stands as a deliberate exception to that rule.

## 3. The page says once what it does — decided (owner, 2026-12-10)
The nickname everywhere, and on the page one passage quoting strata's own description (a refusal-direction
projection; the model declines far fewer requests; removing refusals removes a safety behaviour and the user is
responsible for what the model writes with it on), with the numbers measured on lmk: 50 refusals of 50 without
it, 0 with it; speed unchanged. Reason: with the nickname alone a reader takes it for a speed option, and the
measured speed is the same.

## Open
- What the user writes in config: the agent proposed one key whose value is the file's path, with the scale
  (1.0) and the layers (4–44) fixed at the only combination measured, shown in `lmk status`. Not ruled.
- Where the page lives and what links to it.
- Where it is implemented (both forward paths, RDP-008), the cache identity, acceptance.
