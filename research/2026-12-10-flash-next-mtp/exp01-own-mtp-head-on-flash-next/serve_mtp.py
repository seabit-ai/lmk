"""exp01: `lmk serve` with the fork's list of MTP drafter types extended by qwen4_exp_mtp (mlx-vlm 0.8.3 has the drafter;
the fork lists only qwen3_5_mtp). Nothing else changes."""
import sys

from mlx_engine.model_kit.batched_vision import speculative

speculative.MTP_MODEL_TYPES = speculative.MTP_MODEL_TYPES + ("qwen4_exp_mtp",)
speculative.SUPPORTED_DRAFTER_MODEL_TYPES = speculative.MTP_MODEL_TYPES + speculative.DFLASH_MODEL_TYPES
print(f"fmt: drafter types now {speculative.MTP_MODEL_TYPES}", file=sys.stderr, flush=True)

from lmk.cli import main

sys.exit(main(["serve"]))
