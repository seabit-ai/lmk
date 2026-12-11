"""exp09: exp07's timing, with the per-row ("decode-equivalent") products of a multi-token forward switched off
as FMT_PATCH says: "proj" — `_row_invariant_quantized_projection` becomes a plain `linear(x)`; "moe" — the MoE's
per-row branch for 2..DECODE_BLOCK_SIZE tokens is skipped (DECODE_BLOCK_SIZE = 1), so it takes the ordinary
gather_qmm path; "both". From exp07:
 for each target forward of 1 or 2 tokens, time two parts with only two synchronizations: building the
forward (the Python call returning lazy arrays; any evaluation the model forces inside the call counts here too)
and running it (mx.eval of the outputs). The batch-invariant decode is off (as exp05) so 1-token steps and 2-token
verifies run the same code. FMT_DRAFT=1 allows the Qwen4-exp head with the reset shim (as exp02). Counting starts
when the file $FMT_TIMING.go exists (the run script creates it after a warm-up request)."""
import atexit, json, os, sys, time

import mlx.core as mx
from mlx_vlm.speculative.common import generation_stream
from mlx_vlm.models.qwen4_exp import language as L

L.LanguageModel._supports_batch_invariant_decode = lambda self: False
PATCH = os.environ.get("FMT_PATCH", "")
if PATCH in ("proj", "both"):
    L._row_invariant_quantized_projection = lambda linear, x: linear(x)
if PATCH in ("moe", "both"):
    from mlx_vlm.models import switch_layers
    switch_layers.DECODE_BLOCK_SIZE = 1
print(f"fmt: patch {PATCH!r}", file=sys.stderr, flush=True)
if os.environ.get("FMT_DRAFT") == "1":
    from mlx_engine.model_kit.batched_vision import speculative
    from mlx_vlm.speculative.drafters.qwen4_exp_mtp.qwen4_exp_mtp import Qwen4ExpMTPDraftModel
    speculative.MTP_MODEL_TYPES = speculative.MTP_MODEL_TYPES + ("qwen4_exp_mtp",)
    speculative.SUPPORTED_DRAFTER_MODEL_TYPES = speculative.MTP_MODEL_TYPES + speculative.DFLASH_MODEL_TYPES
    _reset = Qwen4ExpMTPDraftModel.reset
    Qwen4ExpMTPDraftModel.reset = lambda self, target_model, left_padding=None: _reset(self, target_model)

OUT = os.environ["FMT_TIMING"]
GO = OUT + ".go"
stats = {}   # T -> [build_ms, run_ms, forwards]


def sync():
    mx.synchronize(generation_stream)
    mx.synchronize()


def dump():
    line = {t: {"forwards": n, "build_ms": round(b / n, 2), "run_ms": round(r / n, 2), "total_ms": round((b + r) / n, 2)}
            for t, (b, r, n) in stats.items() if n}
    with open(OUT, "a") as f:
        f.write(json.dumps(line) + "\n")


_lm_call = L.LanguageModel.__call__
def lm_call(self, inputs, *a, **k):
    t = int(inputs.shape[1]) if inputs is not None and inputs.ndim == 2 else None
    if t not in (1, 2) or not os.path.exists(GO):
        return _lm_call(self, inputs, *a, **k)
    sync(); t0 = time.perf_counter()
    out = _lm_call(self, inputs, *a, **k)
    t1 = time.perf_counter()
    mx.eval([x for x in (out.logits, *(out.hidden_states or [])) if x is not None]); sync()
    t2 = time.perf_counter()
    s = stats.setdefault(t, [0.0, 0.0, 0])
    s[0] += (t1 - t0) * 1000; s[1] += (t2 - t1) * 1000; s[2] += 1
    if s[2] % 100 == 0:
        dump()
    return out
L.LanguageModel.__call__ = lm_call
atexit.register(dump)
print("fmt: build/run timing installed", file=sys.stderr, flush=True)

from lmk.cli import main

sys.exit(main(["serve"]))
