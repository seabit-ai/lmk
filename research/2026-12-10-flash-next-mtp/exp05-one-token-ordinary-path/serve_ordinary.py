"""exp05: `lmk serve` without a draft, with one change: the model reports that it does not support the batch-invariant
decode forward, so a one-token step takes the ordinary forward — the path a 2-token verify takes (FMT-007)."""
import sys

from mlx_vlm.models.qwen4_exp.language import LanguageModel

LanguageModel._supports_batch_invariant_decode = lambda self: False
print("fmt: batch-invariant decode off", file=sys.stderr, flush=True)

from lmk.cli import main

sys.exit(main(["serve"]))
