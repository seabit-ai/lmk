"""exp04: exp02's server (qwen4_exp_mtp allowed, reset shim) plus wall-clock timing of each phase of a draft round.
Each wrapper waits for the GPU (mx.synchronize on both streams) before and after its call, so the phases are
attributed, not overlapped: the timed run is itself slower than exp02. Every 200 rounds and at exit it appends one
JSON line of per-phase means (ms) to $FMT_TIMING."""
import atexit, json, os, sys, time

import mlx.core as mx
from mlx_engine.model_kit.batched_vision import speculative
from mlx_vlm.speculative import mtp as _mtp
from mlx_vlm.speculative.common import generation_stream
from mlx_vlm.speculative.drafters.mtp_base import AutoregressiveMTPDraftModel
from mlx_vlm.speculative.drafters.qwen4_exp_mtp.qwen4_exp_mtp import Qwen4ExpMTPDraftModel

speculative.MTP_MODEL_TYPES = speculative.MTP_MODEL_TYPES + ("qwen4_exp_mtp",)
speculative.SUPPORTED_DRAFTER_MODEL_TYPES = speculative.MTP_MODEL_TYPES + speculative.DFLASH_MODEL_TYPES
_reset = Qwen4ExpMTPDraftModel.reset
Qwen4ExpMTPDraftModel.reset = lambda self, target_model, left_padding=None: _reset(self, target_model)

OUT = os.environ["FMT_TIMING"]
sums, counts, rounds = {}, {}, [0]


def sync():
    mx.synchronize(generation_stream)
    mx.synchronize()


def dump():
    if counts:
        line = {"rounds": rounds[0], **{k: round(sums[k] / counts[k], 2) for k in sums}, "n": dict(counts)}
        with open(OUT, "a") as f:
            f.write(json.dumps(line) + "\n")


def timed(name, fn, force=None):
    def wrapper(*a, **k):
        sync(); t = time.perf_counter()
        out = fn(*a, **k)
        if force:
            mx.eval(*force(out))
        sync(); ms = (time.perf_counter() - t) * 1000
        sums[name] = sums.get(name, 0.0) + ms; counts[name] = counts.get(name, 0) + 1
        return out
    return wrapper


_round = speculative.speculative_round
def round_wrapper(*a, **k):
    sync(); t = time.perf_counter()
    out = _round(*a, **k)
    mx.eval(out.hidden); sync()
    ms = (time.perf_counter() - t) * 1000
    sums["round"] = sums.get("round", 0.0) + ms; counts["round"] = counts.get("round", 0) + 1
    sums["tokens_per_round"] = sums.get("tokens_per_round", 0.0) + sum(len(x) for x in out.new_tokens)
    counts["tokens_per_round"] = counts.get("tokens_per_round", 0) + 1
    rounds[0] += 1
    if rounds[0] % 200 == 0:
        dump()
    return out


speculative.speculative_round = round_wrapper
_mtp._mtp_draft_block_active = timed("draft", _mtp._mtp_draft_block_active, lambda o: [o])
speculative._verify_block = timed("verify", speculative._verify_block,
                                  lambda v: [x for x in (v.hidden, v.target_tokens) if x is not None])
_mtp._speculative_walk_batch = timed("walk", _mtp._speculative_walk_batch)
AutoregressiveMTPDraftModel.accept_verified_tokens_batch = timed(
    "accept", AutoregressiveMTPDraftModel.accept_verified_tokens_batch)
speculative._keep = timed("keep", speculative._keep)
_mtp._mtp_draft_hidden = timed("draft_hidden", _mtp._mtp_draft_hidden, lambda o: [o])
atexit.register(dump)
print("fmt: timing installed", file=sys.stderr, flush=True)

from lmk.cli import main

sys.exit(main(["serve"]))
