# exp20 — Qwen4's MTP head in mlx-vlm's own generation loop: the upper bound before any engine work

## 目的
exp19 stopped before the first token: the engine's round code is written for the Qwen3.5 head's interface, and
Qwen4's head (`AutoregressiveMTPDraftModel`) is a different kind — it keeps its own attention cache and wants the
target's hidden states for the whole prompt. Wiring that into the engine is several hundred lines. Before
writing them: what does this head give in mlx-vlm's own loop, where it is at home?

## 对比基准
The same script without a draft, same process, same prompts (not `lmk bench`: mlx-vlm's loop is not the
engine's batched path, so only the ratio carries over, not the absolute tok/s).

## 方法
`probe.py`: load lmstudio's 4-bit Qwen4 and the split head (exp19) with mlx-vlm 0.8.3, thinking off, 400 new
tokens, the two `lmk bench` decode prompts (prose: a 250-word story; code: an LRU cache class) and one tools-shaped
prompt (a tool result with a file in it, then "rewrite it"). Greedy and the model's own sampling (temp 1.0,
top_p 0.95, top_k 20, seed fixed). Arms: no draft; head bf16 and 4-bit; block size as configured (2 = one
drafted token a round) and 3, 4, 6. One warm-up generation before timing. mlx-vlm's name check on the target
(`qwen4_exp…`, exp19) is patched out in the script. M3 Ultra 96 GB, nothing else generating.

## 预期（跑之前写）
1. It runs in mlx-vlm's loop once the name check is out of the way (75%).
2. Acceptance (accepted / drafted): 50–75% at one drafted token a round, falling with a bigger block (60%).
3. Best arm against no draft: prose +0–15%, code +10–35% (50%). A net loss at every block size: 25%.
4. bf16 and 4-bit heads: acceptance within 3 points of each other (70%).
5. Greedy output with the draft equals greedy output without for at least the first 50 tokens (70%).

## 运行
`./run.sh`

## 结果
2026-12-08, lmk 1022f2d, mlx-vlm 0.8.3 (Neywa-Labs d3effe6), M3 Ultra 96 GB, one generation at a time, thinking off,
up to 400 new tokens; `raw/<arm>.jsonl`. Decode tok/s, ×control, accepted/drafted, drafted tokens per round.
`b0` = block size as configured; mlx-vlm adapts the block by itself (1.2 drafted a round on prose, 2.9 on code).

| arm | prose, greedy | code, greedy | tools, greedy | prose, sampled | code, sampled | tools, sampled |
|---|---|---|---|---|---|---|
| no draft | 69.1 | 69.2 | 69.0 | 66.3 | 66.2 | 66.2 |
| bf16, as configured | 57.8 ×0.84 · 46% | 94.4 ×1.36 · 78% | 82.4 ×1.19 · 64% | 53.0 ×0.80 · 41% | 80.4 ×1.21 · 63% | 71.4 ×1.08 · 56% |
| bf16, block 3 | 58.4 ×0.85 · 51% | 87.9 ×1.27 · 88% | 81.3 ×1.18 · 77% | 54.3 ×0.82 · 45% | 77.3 ×1.17 · 75% | 69.5 ×1.05 · 64% |
| bf16, block 4 | 57.8 ×0.84 · 46% | 95.4 ×1.38 · 78% | 82.5 ×1.20 · 64% | 53.8 ×0.81 · 41% | 80.3 ×1.21 · 63% | 71.0 ×1.07 · 56% |
| bf16, block 6 | 56.8 ×0.82 · 39% | 102.2 ×1.48 · 63% | 79.1 ×1.15 · 44% | 52.4 ×0.79 · 35% | 74.6 ×1.13 · 49% | 67.8 ×1.02 · 39% |
| 4-bit, as configured | 57.6 ×0.83 · 44% | 91.5 ×1.32 · 73% | 80.8 ×1.17 · 62% | 53.7 ×0.81 · 41% | 80.9 ×1.22 · 63% | 68.8 ×1.04 · 53% |

(`4bit-b4` equals `4bit-b0` to the digit, `bf16-b4` nearly equals `bf16-b0`: the configured policy already tops out at block 4.)

**Prose is slower with the head at every block size, by 15–21%; code is faster by 13–48%; the tools-shaped
rewrite by 2–20%.** With the model's own sampling (what lmk serves by default) the gains are the smaller ones:
code +13–22%, tools +2–8%, prose −18–21%. The first 50 tokens of every greedy run equal the control's.

One prompt per kind, one run each: the spread between runs is not measured.

### Against the expectations
1. Runs once the name check is patched — yes.
2. Acceptance 50–75% at one drafted token a round — code and tools yes, prose below (41–51%).
3. "prose +0–15%" — wrong, a loss everywhere; I gave a loss 25%. Code +10–35% — yes for most arms.
4. bf16 against 4-bit within 3 points — within 5 (78 / 73 on greedy code), otherwise yes.
5. Greedy output equal for 50 tokens — yes, all arms.

### What this says about the engine work
The head in its own loop is a trade, not a gain: an agent step that writes code or a tool call gets faster, one
that writes prose gets slower, and a served default cannot know which is coming. The 27B's head was a gain on
both (39.7 → 45 / 55). Wiring this head into the engine would also bring its limits (it wants the target's
hidden states for the whole prompt, which a restored cache does not have, and equal acceptance across the rows
of a batch). Not started; see exp21 for the other drafter.
