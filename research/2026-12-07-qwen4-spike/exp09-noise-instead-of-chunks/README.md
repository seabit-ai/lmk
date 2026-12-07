# exp09: does a 1e-6 nudge move Qwen4's output as much as cutting the prompt does?

Date 2026-12-07. Same setup as exp08 (mlx-vlm only, float32 activations, Qwen4 4-bit,
the 6,765-token prompt).

## Question

exp08: in float32 a 512-token cut starts as a difference below 1e-5 in the first
layers and ends as a different top token (TV 0.43). Either the model amplifies *any*
tiny perturbation that much on this prompt — then cutting is just one way to perturb
it and there is no defect in the chunk path — or cutting does something a random
nudge of the same size does not.

## Method

`noise.py`: one piece every time, never cut. Reference: clean float32 embeddings. Then
the same with Gaussian noise added to the embeddings, scaled so its norm is 1e-6, 1e-5
and 1e-3 of the embeddings' norm (seed 0), and — as a second kind of nudge that is not
random — the embeddings rounded to bfloat16 and back (about 4e-3). Same per-layer
metric and full-vocabulary TV as exp07/08. For scale, exp08's cut-at-512 run reached
1e-5 by layer 5 and TV 0.43; cut-at-2,048 reached 1e-5 by layer 6 and TV 0.009.

## Expectations (written before the run)

| # | What | Expected | Confidence |
|---|---|---|---|
| 1 | Noise 1e-6 | final relative difference above 0.01 and TV above 0.05: the model amplifies | low-medium — exp08's smooth layer-by-layer growth looks like amplification, not like an event at a boundary; but I have no independent measure of this model's sensitivity |
| 2 | Noise 1e-3, and the bf16 round-trip | TV at least as large as exp08's cut-at-512 (0.43) if 1 holds | low |
| 3 | If 1 fails (TV near 0 at 1e-6 and 1e-5) | then a cut does something noise does not: look for a defect at the chunk boundary | — |

## Results (2026-12-07; `raw/result.jsonl`)

One piece every time. Reference (clean float32): `The` at p = 0.87.

| nudge on the embeddings | layer 0 | layer 15 | layer 31 | layer 39 | TV | top token (p) |
|---|---|---|---|---|---|---|
| Gaussian, 1e-6 of the norm | 1.0e-6 | 5.9e-5 | 0.056 | 0.239 | 0.063 | `The` (0.81) |
| Gaussian, 1e-5 | 6.3e-6 | 5.7e-4 | 0.059 | 0.166 | **0.39** | **`</think>` (0.50)** |
| Gaussian, 1e-3 | 8.9e-4 | 1.1e-3 | 0.072 | 0.103 | 0.12 | `The` (0.76) |
| bf16 round-trip | 0 | 0 | 0 | 0 | 0 | `The` (0.87) — the embeddings were already bf16-exact; this nudge was no nudge |

| # | Expected | Got |
|---|---|---|
| 1 | Noise 1e-6: final difference above 0.01, TV above 0.05 | **yes** — 0.24 and 0.063 |
| 2 | Larger nudges at least as large as the cut's 0.43 | no simple order: 1e-5 gives 0.39 and flips the token, 1e-3 gives 0.12 and does not |
| 3 | (the alternative) | not the case |

**A cut is not special.** A random nudge of one part in a million, with no chunking at
all, grows about 10^5-fold through the 40 layers and moves the first token's
distribution as much as cutting the prompt does; at one part in 100,000 it flips the
same token the 512 cut flips. The size of the effect is not monotonic in the size of
the nudge, which is what a decision sitting near a tipping point looks like: at effort
`low` this prompt leaves "think first" at 0.87 and "answer directly" at most of the rest.

What this does not establish: why this model amplifies (the architecture's discrete
choices, the 4-bit weights, or mlx-vlm's implementation); whether other prompts and
later positions are as sensitive; whether the full-precision model behaves the same.
One prompt, one position.
