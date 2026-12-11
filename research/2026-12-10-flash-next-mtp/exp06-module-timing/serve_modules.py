"""exp06: wall-clock time of each module of the target's forward, for forwards of 1 token and of 2 tokens.
Both take the ordinary forward: the batch-invariant decode is switched off (as exp05), so a 1-token step and a
2-token verify run the same code. With FMT_DRAFT=1 the Qwen4-exp head is allowed and `reset` shimmed (as exp02).
Each timed module call is wrapped in GPU synchronizations, so the forward is slower than in use; read shares and
the 1-vs-2 ratio, not absolute speed. Only calls inside the target LanguageModel's forward with 1 or 2 input tokens
count (the draft head reuses the decoder layer class, prefill has more tokens). Appends per-T means to $FMT_TIMING."""
import atexit, json, os, sys, time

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
current = [None]            # T of the target forward in progress, or None
stats = {}                  # T -> {name: [total_ms, calls]}, plus "forwards"


def sync():
    mx.synchronize(generation_stream)
    mx.synchronize()


def add(t, name, ms):
    s = stats.setdefault(t, {}).setdefault(name, [0.0, 0])
    s[0] += ms; s[1] += 1


def dump():
    lines = {}
    for t, d in stats.items():
        n = d.get("forward", [0, 0])[1]
        if n:
            lines[t] = {"forwards": n, **{k: round(v[0] / n, 2) for k, v in d.items()},
                        "calls_per_forward": {k: round(v[1] / n, 1) for k, v in d.items()}}
    with open(OUT, "a") as f:
        f.write(json.dumps(lines) + "\n")


def wrap_module(cls, name):
    original = cls.__call__
    def call(self, *a, **k):
        t = current[0]
        if t is None:
            return original(self, *a, **k)
        sync(); start = time.perf_counter()
        out = original(self, *a, **k)
        mx.eval(out); sync()
        add(t, name, (time.perf_counter() - start) * 1000)
        return out
    cls.__call__ = call


for cls, name in [(L.Qwen4ExpPLELayer, "ple_ngram"), (L.Qwen4ExpGatedResidual, "hyper_connection"),
                  (L.Qwen4ExpGatedDeltaNet, "linear_attention"), (L.Qwen4ExpAttention, "full_attention"),
                  (L.Qwen4ExpSparseMoeBlock, "moe")]:
    wrap_module(cls, name)

_lm_call = L.LanguageModel.__call__
def lm_call(self, inputs, *a, **k):
    t = int(inputs.shape[1]) if inputs is not None and inputs.ndim == 2 else None
    if t not in (1, 2) or current[0] is not None:
        return _lm_call(self, inputs, *a, **k)
    current[0] = t
    try:
        sync(); start = time.perf_counter()
        out = _lm_call(self, inputs, *a, **k)
        mx.eval([x for x in (out.logits, *(out.hidden_states or [])) if x is not None]); sync()
        add(t, "forward", (time.perf_counter() - start) * 1000)
    finally:
        current[0] = None
    if sum(v["forward"][1] for v in stats.values() if "forward" in v) % 100 == 0:
        dump()
    return out
L.LanguageModel.__call__ = lm_call
atexit.register(dump)
print("fmt: module timing installed", file=sys.stderr, flush=True)

from lmk.cli import main

sys.exit(main(["serve"]))
