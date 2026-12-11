"""exp10: `lmk serve` as in use (batch-invariant decode on, no timing). FMT_DRAFT=1 allows the Qwen4-exp head with the
reset shim (as exp02). FMT_PATCH=proj makes `_row_invariant_quantized_projection` a plain `linear(x)` (as exp09
`proj`): every forward of more than one token — verifies and prompt reads — then uses ordinary batched products in
those projections."""
import os, sys

from mlx_vlm.models.qwen4_exp import language as L

if os.environ.get("FMT_DRAFT") == "1":
    from mlx_engine.model_kit.batched_vision import speculative
    from mlx_vlm.speculative.drafters.qwen4_exp_mtp.qwen4_exp_mtp import Qwen4ExpMTPDraftModel
    speculative.MTP_MODEL_TYPES = speculative.MTP_MODEL_TYPES + ("qwen4_exp_mtp",)
    speculative.SUPPORTED_DRAFTER_MODEL_TYPES = speculative.MTP_MODEL_TYPES + speculative.DFLASH_MODEL_TYPES
    _reset = Qwen4ExpMTPDraftModel.reset
    Qwen4ExpMTPDraftModel.reset = lambda self, target_model, left_padding=None: _reset(self, target_model)
if os.environ.get("FMT_PATCH") == "proj":
    L._row_invariant_quantized_projection = lambda linear, x: linear(x)
print(f"fmt: draft {os.environ.get('FMT_DRAFT')!r} patch {os.environ.get('FMT_PATCH')!r}", file=sys.stderr, flush=True)

from lmk.cli import main

sys.exit(main(["serve"]))
