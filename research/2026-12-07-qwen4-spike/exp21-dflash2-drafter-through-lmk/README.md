# exp21 — a third-party DFlash 2 drafter for Qwen4, through lmk

## 目的
`RadixArk/Qwen4-35B-A3B-Dflash2` (Apache 2.0, 0.79 GB bf16, found 2026-12-08; Q4-007 said no DFlash drafter
existed for Qwen4 — true on 12-07 as far as I looked) is the same kind of drafter lmk already serves for the 27B
(`dflash_config`, 5 layers, block 8, target layers 19/23/27/31/35). Does the engine take it as it is, and is it
a gain where the model's own head (exp20) was a trade?

## 对比基准
exp19's `nodraft` arm, run the same day through the same script (lmk bench: prose and code decode, greedy? — lmk
bench uses the model's sampling with a fixed seed), and exp20's ratios for the MTP head.

## 方法
`fetch.sh` downloads the drafter; `run.sh` = exp19's script with arms `nodraft`, `dflash2` (`draft_weights:` the
folder; the engine worktree `.engine/mlx-engine-qwen4` with nothing but exp19's two edits). `lmk bench` + the
two-step tools chat. If lmk's config refuses a DFlash folder for a `model.repo` model, that is the first finding.

## 预期（跑之前写）
1. lmk or the engine refuses it somewhere before the first token (70%): lmk's `draft_weights` path was built for
   MTP heads ("for this model only MTP heads can be used" is in `drafts.py`), and the engine's DFlash round has
   only ever met Qwen3.8 — Qwen4's hidden states are four streams wide.
2. If it runs: acceptance per round well under the card's 4.35 tokens (their target is an NVFP4 build on other
   hardware; ours is 4-bit MLX): 2–3.5 accepted per round (50%).
3. If it runs: code faster than the MTP head's +21% (sampled) (55%); prose not slower than no draft (50%).

## 运行
`./fetch.sh && ./run.sh nodraft dflash2`

## 结果
2026-12-08, lmk 6be1e6f, engine 19005d2 + exp19's two edits. The drafter does not load.

- To get past lmk's config (a DFlash folder is refused for `model.repo`), the drafter was registered for the tested
  model in `models.py` for the run (`drafts={"dflash2": "RadixArk/Qwen4-35B-A3B-Dflash2"}`; not kept), and fetched
  with `lmk pull` (0.8 GB, `raw/pull.txt`) — so `fetch.sh` was not needed and does not exist.
- `nodraft` (`raw/bench-nodraft.txt`): 1,437 tok/s prefill, 0.25 s cached first token, 69.3 tok/s prose, 69.2 code —
  the same as the listing's numbers, so the day's control is the model page.
- `dflash2` (`raw/serve-dflash2.log`): `lmk serve` exits while loading the draft — mlx-vlm's DFlash 2 config refuses
  it: **"DFlash2 causal draft blocks are not currently supported."** The drafter's config has `is_causal: true`
  (plus a rank-256 selector and a convolution, which the config class does know). Same line in mlx-vlm main today.

### Against the expectations
1. Refused before the first token — yes, but by neither of the two things I named: lmk's config refusal I stepped
   around, and the engine's round never ran. It is the drafter's variant that mlx-vlm does not implement.
2–3. Not reached.

Using this drafter means implementing causal DFlash 2 blocks in MLX from SGLang's code — a port of someone else's
model, not wiring. Not started.
