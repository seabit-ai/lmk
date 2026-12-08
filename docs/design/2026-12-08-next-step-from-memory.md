# The next step continues from memory even when the client drops the thinking

2026-12-08. Evidence: `research/2026-12-07-qwen4-spike/` exp24, exp25, exp26 (Q4-034, Q4-035).

## The problem
lmk keeps the conversation it answered last in memory and continues from there when the next request is that
conversation's next step. With thinking on, a client that sends back only the answer makes the new prompt part
ways with what the model generated, so the held state has to go back to the end of the prompt. The attention
caches can be cut back; the recurrent layers of the Qwen hybrids cannot, and the engine dropped the whole state
and read the disk checkpoint instead: 1.4–1.5 s to the first token at 107k tokens instead of 0.23 s (Qwen4), 1.9 s
at 31k on the 27B.

## Decision (owner: "y", 2026-12-08)
The engine keeps the recurrent layers' state from **one token before the end of the prompt** (references to
arrays the model has already computed — tens of MiB, no copy of the attention caches). A follow-up that parts
ways after that point goes back there: cut the attention caches, put the kept state in. The cache thread only
checks that this is possible; the generation thread does it.

One token before the end, not the end: the 27B's template opens thinking with `<think>` + newline and writes a
past turn without reasoning as `<think>` + two newlines (one token) + `</think>`, so the last prompt token itself
differs. To have that point, the final prefill call is exactly one token on models with recurrent layers.

Measured (exp26, M3 Ultra 96 GB, one request, thinking on, answer-only client): 27B at 31k 1.91 s → 0.47 s;
Qwen4 at 107k 1.4 s → 0.29 s; answers right.

**Cost, accepted:** one more model call per request on these models. Qwen4 at 107k with thinking off: 0.23 s →
0.27–0.34 s. Not measured on the 27B or at other sizes.

## Rejected
- **Keep the state at the very end of the prompt** (no extra call, free). Measured: never applies on the 27B, for
  the template reason above. It would have fixed Qwen4 only.
- **Let lmk tell the engine how many tokens the template rewrites** (mine; built, then dropped). lmk rendered a
  two-turn probe at the first request, found 1 for the 27B with thinking on and 0 for Qwen4 or thinking off, and
  passed it per request, so only the 27B with thinking on paid for the extra call. Owner: "does it worth the
  complexity?" / "budget of complexity" — one more engine parameter through four call sites and a template probe
  in lmk, to win back 40–100 ms at 107k. Reopen if that cost turns out larger elsewhere.
- **A switch** (on / off / auto) for keeping the conversation in memory: nothing to choose — the state is already
  held, the fix adds tens of MiB.

## Not covered
Two conversations taking turns (one slot); whether the held state (about 8 GB at 324k) is counted by the memory
guard; behaviour at 324k.
