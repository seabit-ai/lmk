# The prompt from code — acceptance of the 27B's renderer

Design: [`docs/design/2026-12-09-prompt-from-code.md`](../../docs/design/2026-12-09-prompt-from-code.md) (points 1–5).
This folder holds the acceptance runs of point 5. Findings are numbered `PFC-nnn`.

Machine for every number here: Apple M3 Ultra, 96 GB.

## Findings

### PFC-001 — text that spells a marker: "as text" can be cut two ways, and the cache cares which

exp02. Where message content spells a marker, the template path (transformers' sanitizing) encodes the spelling by
itself and the text on either side by itself; encoding the whole stretch with added tokens off — the first version
of the code path — lets the spelling's first and last characters merge with their neighbours (`` `< ``, `` >` ``).
Both are plain text and neither can become a control token. They are different tokens, so a conversation cached
under one is cold under the other from the first spelling on. Seen on a conversation built from this repo's design
documents: 39 differing places in 58,765 tokens.

Decision (agent, flagged to the owner): the code path cuts the way the template path does. Reasons: conversations
already cached by the released build stay hits, including the ones that read a chat template or this repo; the
equality test of design point 3 then covers every conversation, with no group set aside; and the measured results
for planted lines under the template path (0 of 10 on the 27B) carry over by token identity. Rejected: keeping the
whole-stretch encoding — nothing measured says the model reads either cut better, and it costs a cold read once
per affected conversation at every switch between the two paths (a template revision that is not registered yet
sends a user back to the template path).
