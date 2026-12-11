"""exp08: cProfile over the build of target forwards of 1 and 2 tokens (50 each, after a warm-up), to find which
Python functions and mlx ops are called per token. Batch-invariant decode off (as exp05/07); FMT_DRAFT=1 allows the
head (as exp02). Writes $FMT_TIMING.T.txt: per function, calls per forward and cumulative ms per forward.
Each counted forward is evaluated and synchronized at its end, so forwards do not overlap."""
import cProfile, io, os, pstats, sys

import mlx.core as mx
from mlx_vlm.speculative.common import generation_stream
from mlx_vlm.models.qwen4_exp import language as L

L.LanguageModel._supports_batch_invariant_decode = lambda self: False
if os.environ.get("FMT_DRAFT") == "1":
    from mlx_engine.model_kit.batched_vision import speculative
    from mlx_vlm.speculative.drafters.qwen4_exp_mtp.qwen4_exp_mtp import Qwen4ExpMTPDraftModel
    speculative.MTP_MODEL_TYPES = speculative.MTP_MODEL_TYPES + ("qwen4_exp_mtp",)
    speculative.SUPPORTED_DRAFTER_MODEL_TYPES = speculative.MTP_MODEL_TYPES + speculative.DFLASH_MODEL_TYPES
    _reset = Qwen4ExpMTPDraftModel.reset
    Qwen4ExpMTPDraftModel.reset = lambda self, target_model, left_padding=None: _reset(self, target_model)

OUT = os.environ["FMT_TIMING"]
GO = OUT + ".go"
N = 50
profiles, counts = {}, {}


def report(t):
    s = io.StringIO()
    st = pstats.Stats(profiles[t], stream=s)
    rows = []
    for (file, line, fn), (cc, nc, tt, ct, callers) in st.stats.items():
        rows.append((nc / N, ct * 1000 / N, tt * 1000 / N, f"{os.path.basename(file)}:{line}:{fn}"))
    rows.sort(key=lambda r: -r[0])
    with open(f"{OUT}.{t}.txt", "w") as f:
        f.write(f"# {N} forwards of {t} token(s); calls per forward, cumulative ms per forward, own ms per forward\n")
        for nc, ct, tt, name in rows:
            f.write(f"{nc:10.1f} {ct:9.2f} {tt:9.2f}  {name}\n")


_lm_call = L.LanguageModel.__call__
def lm_call(self, inputs, *a, **k):
    t = int(inputs.shape[1]) if inputs is not None and inputs.ndim == 2 else None
    if t not in (1, 2) or not os.path.exists(GO) or counts.get(t, 0) >= N:
        return _lm_call(self, inputs, *a, **k)
    mx.synchronize(generation_stream); mx.synchronize()
    p = profiles.setdefault(t, cProfile.Profile())
    p.enable()
    out = _lm_call(self, inputs, *a, **k)
    p.disable()
    mx.eval([x for x in (out.logits, *(out.hidden_states or [])) if x is not None])
    mx.synchronize(generation_stream); mx.synchronize()
    counts[t] = counts.get(t, 0) + 1
    if counts[t] == N:
        report(t)
    return out
L.LanguageModel.__call__ = lm_call
print("fmt: profiler installed", file=sys.stderr, flush=True)

from lmk.cli import main

sys.exit(main(["serve"]))
