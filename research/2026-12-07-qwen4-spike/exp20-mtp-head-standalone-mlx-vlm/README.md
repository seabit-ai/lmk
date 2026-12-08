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
(not run yet)
