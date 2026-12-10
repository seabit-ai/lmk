"""exp01: `lmk serve` with a direction projected out of the residual stream after chosen layers.
env: RDP_VECTOR (a GGUF controlvector; unset = no projection), RDP_SCALE (default 1.0), RDP_FIRST / RDP_LAST
(default 4 / 44), RDP_COUNT_FROM (0 or 1: is direction.N applied after layer N counted from 0, or from 1)."""
import os
import struct
import sys

import mlx.core as mx
import numpy as np


def read_directions(path: str) -> dict[int, np.ndarray]:
    """direction.N -> float32 vector, from a GGUF v3 file with F32 tensors."""
    f = open(path, "rb")
    rd = lambda fmt: struct.unpack("<" + fmt, f.read(struct.calcsize("<" + fmt)))[0]
    string = lambda: f.read(rd("Q")).decode()
    assert f.read(4) == b"GGUF" and rd("I") == 3
    n_tensors, n_kv = rd("Q"), rd("Q")
    scalar = {0: "B", 1: "b", 2: "H", 3: "h", 4: "I", 5: "i", 6: "f", 7: "?", 10: "Q", 11: "q", 12: "d"}

    def value(t):
        if t == 8: return string()
        if t == 9:
            et, n = rd("I"), rd("Q")
            return [value(et) for _ in range(n)]
        return rd(scalar[t])

    meta = {}
    for _ in range(n_kv):
        key = string(); meta[key] = value(rd("I"))
    infos = []
    for _ in range(n_tensors):
        name = string(); dims = [rd("Q") for _ in range(rd("I"))]; dtype, offset = rd("I"), rd("Q")
        assert dtype == 0, f"{name}: not F32"
        infos.append((name, dims, offset))
    align = meta.get("general.alignment", 32)
    base = (f.tell() + align - 1) // align * align
    out = {}
    for name, dims, offset in infos:
        f.seek(base + offset)
        v = np.frombuffer(f.read(4 * int(np.prod(dims))), dtype="<f4").astype(np.float32)
        out[int(name.rsplit(".", 1)[1])] = v / np.linalg.norm(v)
    print(f"rdp: {len(out)} directions of {len(next(iter(out.values())))} values from {os.path.basename(path)}; "
          f"metadata {dict((k, v) for k, v in meta.items() if not isinstance(v, list))}", file=sys.stderr, flush=True)
    return out


def install():
    from mlx_vlm.models.qwen4_exp import language

    vector = os.environ.get("RDP_VECTOR")
    scale = float(os.environ.get("RDP_SCALE", "1.0"))
    first, last = int(os.environ.get("RDP_FIRST", "4")), int(os.environ.get("RDP_LAST", "44"))
    count_from = int(os.environ.get("RDP_COUNT_FROM", "0"))
    directions = read_directions(vector) if vector else {}
    layer_of, built, calls = {}, [0], [0]
    cls = language.Qwen4ExpDecoderLayer
    init, call = cls.__init__, cls.__call__

    def new_init(self, config, layer_idx, *a, **k):
        init(self, config, layer_idx, *a, **k)
        built[0] += 1
        n = layer_idx + count_from          # the N of direction.N for this layer
        if first <= n <= last and n in directions:
            layer_of[id(self)] = mx.array(directions[n])
        if built[0] == config.num_hidden_layers:
            print(f"rdp: {built[0]} layers built, {len(layer_of)} projected (direction.{first}..{last}, counted from "
                  f"{count_from}), scale {scale}", file=sys.stderr, flush=True)

    def new_call(self, hidden_states, *a, **k):
        out = call(self, hidden_states, *a, **k)
        v = layer_of.get(id(self))
        if v is None:
            return out
        calls[0] += 1
        if calls[0] == 1:
            print(f"rdp: first projected call, output shape {out.shape} dtype {out.dtype}", file=sys.stderr, flush=True)
        streams = out.reshape(*out.shape[:-1], -1, v.shape[0]).astype(mx.float32)
        streams = streams - scale * (streams @ v)[..., None] * v
        return streams.reshape(out.shape).astype(out.dtype)

    cls.__init__, cls.__call__ = new_init, new_call

    # exp05: count forwards by path, at the first projected layer
    counts = {"call one": 0, "call many": 0, "bypass one": 0, "bypass many": 0}
    def note(kind, hidden):
        counts[f"{kind} {'one' if hidden.shape[1] == 1 else 'many'}"] += 1
        print(f"rdp-count: {counts}", file=sys.stderr, flush=True)
    counted_call = cls.__call__
    def counting_call(self, hidden_states, *a, **k):
        if getattr(self, "_rdp_first", False): note("call", hidden_states)
        return counted_call(self, hidden_states, *a, **k)
    def counting_init(self, config, layer_idx, *a, **k):
        new_init(self, config, layer_idx, *a, **k)
        self._rdp_first = layer_idx + count_from == first
    cls.__init__, cls.__call__ = counting_init, counting_call
    fwd = language.Qwen4ExpBatchInvariantForward
    bypass = fwd._layer
    def counting_layer(self, layer, hidden, *a, **k):
        if getattr(layer, "_rdp_first", False): note("bypass", hidden)
        return bypass(self, layer, hidden, *a, **k)
    fwd._layer = counting_layer


install()
from lmk.cli import main

sys.exit(main(["serve"]))
