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

## 4. What the user sets — decided (owner, 2026-12-10)
Three things and no more:
1. One config key, `model.experimental_speed_projection: <path to the file>`. Absent = off.
2. Scale 1.0 and layers 4–44, fixed — the values strata's installer writes and the only combination measured
   here. Not settings.
3. `lmk status` shows one line naming the loaded file; the start-up log records it once.

Rejected:
- *Everything strata has* — the agent's reading of the owner's "follow the same practice as strata": also a
  per-request switch (`"experimental_speed_projection": false` in the API) and a mark on every request. The
  owner: "that's too much, can we simplify?" Turning it off = removing the line and restarting.
- *Scale and layer range as config keys.* Nothing but 1.0 / 4–44 was measured (exp03's other scales ran on a
  wrapper that projected only the prompt read, RDP-008).

## 5. Where the page lives — decided (owner, 2026-12-10)
`docs/experimental-speed-projection.md`, linked by one line from the Flash-Next model page and from nowhere
else: not the README, not the output of any command. Reason: the vector fits that one model, so the people who
see the link are the people who can use it; the README does not advertise a hack.

## 6. Errors, the cache, acceptance — decided (owner, 2026-12-10)
- `lmk status` line: `experimental speed projection   <file name> · scale 1.0 · layers 4–44`.
- No file at the path, or a vector whose shape the model does not have: `lmk serve` exits cleanly (exit 0, so
  launchd does not spin) with `model.experimental_speed_projection: no file at <path>` /
  `… this vector has 47 directions of 2,560 values; <model> does not have that shape`.
- Cache identity gains the vector's sha256 only when the key is set; without the key every existing cache
  keeps its identity.
- Implemented in the engine fork, one commit for the feature.
- Acceptance: (a) a count of every forward path — the prompt read and each generated token projected, one
  miss fails (RDP-008); (b) exp02's 50 samples: 0 refused; (c) the quality evaluation level with exp07;
  (d) the shapes not measured yet: a long session with tools, two requests at once, speculative decoding on.
- If speculative decoding cannot be projected on all of its paths, the first version refuses the two together
  at start-up with the reason, never a partial projection.

## Outcome (2026-12-10)
Implemented on branch `refusal-direction`: engine fork `ad2fd74` (`batched_vision/control_vector.py`), lmk
`lmk/projection.py` and the config key; page `docs/experimental-speed-projection.md`, linked from the
Flash-Next model page. Acceptance: `research/2026-12-10-refusal-direction/exp08-acceptance-of-the-product-path`
(RDP-011) — all of point 6's list except what follows.

Two things beyond the rulings, both so that a partial projection cannot happen:
- **`speculative_decoding: true` next to the key is refused when the config loads.** Point 6 allowed this
  if the draft path could not be projected; it could not even be run — lmk has no draft it can load for
  Flash-Next (its head is inside the main weight files, which lmk cannot split).
- **`lmk up` says at once when the file is missing**, before starting the service.

Not done: `make install` on the owner's machine (its resident service is down and its config does not load);
acceptance on a session longer than the agent tasks, and with images.
