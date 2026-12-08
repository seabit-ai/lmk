"""exp02: `lmk serve` with the engine told the GPU working set is small, so that its own context fit comes out at
its minimum. Only the number the fit reads is changed (context_fit reads mx.device_info() once at load)."""
import os
import sys

import mlx.core as mx
import mlx_engine.model_kit.batched_vision.context_fit as context_fit

GIB = 1 << 30
_real = mx.device_info


class _Mx:
    """context_fit's view of mlx.core: everything real except the working set."""
    def __getattr__(self, name):
        return getattr(mx, name)

    @staticmethod
    def device_info():
        info = dict(_real())
        info["max_recommended_working_set_size"] = int(float(os.environ["EXP02_WORKING_SET_GIB"]) * GIB)
        return info


context_fit.mx = _Mx()
from lmk.cli import main  # noqa: E402

sys.exit(main(["serve"]))
