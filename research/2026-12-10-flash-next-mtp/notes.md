# Flash-Next's own MTP head — can lmk use it, and what does it buy?

2026-12-10. The model ships one MTP draft layer. lmk has not used it: Jundot's oQ4e build keeps the head inside the
main weight files (`mtp.*`, 76 tensors in shards 7, 8 and 21 of 21) and `lmk.drafts` cannot split it out. Findings are
numbered `FMT-nnn`.

## Findings
- **FMT-001 (read, not run)** mlx-vlm 0.8.3 already has what lmk lacks: `speculative/drafters/qwen4_exp_mtp`
  (the drafter model) and `Qwen4ExpMTPSplitter` (`split_qwen4_exp_mtp(source, output)`: writes `config.json` +
  `model.safetensors` of the head only). Its `Qwen4ExpModel.sanitize` drops `mtp.` keys from the base model on
  purpose ("a separate speculative artifact"). The fork's `speculative.py` accepts only `qwen3_5_mtp` as an MTP type.

## Decision log
- 2026-12-10 — agent proposed a probe before any design: split the head, load it with the fork's list of drafter
  types extended from outside (a wrapper, nothing in the fork or lmk changes), measure per category. Owner: "y, go".
  Why per category: the drafted/accepted counters are per server; a total over prose, code and tool calls hides the
  one that matters to agents (CLAUDE.md, SPD-022/023).
