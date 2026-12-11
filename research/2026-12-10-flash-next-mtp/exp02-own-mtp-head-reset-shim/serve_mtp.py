"""exp02: exp01's wrapper plus one shim. The fork calls drafter.model.reset(model, left_padding=...) (speculative.py:689);
the Qwen4-exp head's reset(target_model) takes no left_padding (mlx-vlm mtp_base.py:57). The shim accepts and ignores it.
Ignoring is right only for one request at a time (the fork passes None then); the Qwen4-exp cache is QSAKVCache, not a
batch cache. Nothing else changes."""
import sys

from mlx_engine.model_kit.batched_vision import speculative
from mlx_vlm.speculative.drafters.qwen4_exp_mtp.qwen4_exp_mtp import Qwen4ExpMTPDraftModel

speculative.MTP_MODEL_TYPES = speculative.MTP_MODEL_TYPES + ("qwen4_exp_mtp",)
speculative.SUPPORTED_DRAFTER_MODEL_TYPES = speculative.MTP_MODEL_TYPES + speculative.DFLASH_MODEL_TYPES

_reset = Qwen4ExpMTPDraftModel.reset


def reset(self, target_model, left_padding=None):
    if left_padding is not None:
        print(f"fmt: reset got left_padding={left_padding}; ignored", file=sys.stderr, flush=True)
    return _reset(self, target_model)


Qwen4ExpMTPDraftModel.reset = reset
print(f"fmt: drafter types now {speculative.MTP_MODEL_TYPES}; reset shim installed", file=sys.stderr, flush=True)

from lmk.cli import main

sys.exit(main(["serve"]))
