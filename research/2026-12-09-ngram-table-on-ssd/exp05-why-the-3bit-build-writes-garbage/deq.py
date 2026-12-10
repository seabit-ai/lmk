import json, sys
from pathlib import Path
import numpy as np, mlx.core as mx
S = Path(sys.argv[1]); bits=int(sys.argv[2]); gs=int(sys.argv[3]); m = json.loads((S / "model.safetensors.index.json").read_text())["weight_map"]
k = [x for x in m if "ngram_embedding" in x and x.endswith(".weight")][0][:-7]
a = mx.load(str(S / m[k + ".weight"]))
w, s, b = a[k + ".weight"][:64], a[k + ".scales"][:64], a[k + ".biases"][:64]
mx.eval(w, s, b)
gpu = mx.dequantize(w, s, b, group_size=gs, bits=bits); mx.eval(gpu)
with mx.stream(mx.cpu):
    cpu = mx.dequantize(w, s, b, group_size=gs, bits=bits); mx.eval(cpu)
# by hand: unpack `bits`-bit little-endian fields from the uint32 words
words = np.array(w).astype(np.uint64); rows, nw = words.shape; width = nw * 32 // bits
bitstream = ((words[:, :, None] >> np.arange(32, dtype=np.uint64)) & 1).reshape(rows, -1)[:, :width * bits].reshape(rows, width, bits)
q = (bitstream * (1 << np.arange(bits, dtype=np.uint64))).sum(-1).astype(np.float32)
hand = q * np.repeat(np.array(s.astype(mx.float32)), gs, axis=1) + np.repeat(np.array(b.astype(mx.float32)), gs, axis=1)
g, c = np.array(gpu.astype(mx.float32)), np.array(cpu.astype(mx.float32))
print(k[-30:], "gpu-cpu", np.abs(g - c).max(), "gpu-hand", np.abs(g - hand).max(), "cpu-hand", np.abs(c - hand).max(), "absmax", np.abs(hand).max(), gpu.dtype)
