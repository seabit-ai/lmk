"""Is gather_qmm wrong at 512 tokens x 10 experts, or was my big CPU reference? Reference built 16 tokens at a time."""
import json, sys
from pathlib import Path
import mlx.core as mx
S = Path(sys.argv[1]); bits = int(sys.argv[2]); gs = int(sys.argv[3])
m = json.loads((S / "model.safetensors.index.json").read_text())["weight_map"]
mx.random.seed(0)
p = "language_model.model.layers.5.mlp.switch_mlp.gate_proj"
a = mx.load(str(S / m[p + ".weight"])); w, s, b = a[p + ".weight"], a[p + ".scales"], a[p + ".biases"]
width = w.shape[-1] * 32 // bits
for T in (64, 128, 256, 512):
    idx = mx.random.randint(0, w.shape[0], (1, T, 10))
    x = mx.random.normal((1, T, 1, 1, width)).astype(mx.bfloat16)
    got = mx.gather_qmm(x, w, s, b, rhs_indices=idx, transpose=True, group_size=gs, bits=bits).astype(mx.float32); mx.eval(got)
    worst = 0.0
    for t0 in range(0, T, 16):
        with mx.stream(mx.cpu):
            flat = idx[:, t0:t0 + 16].reshape(-1)
            dense = mx.dequantize(w[flat], s[flat], b[flat], group_size=gs, bits=bits).astype(mx.float32).reshape(1, -1, 10, w.shape[1], width)
            ref = x[:, t0:t0 + 16].astype(mx.float32) @ dense.swapaxes(-1, -2); mx.eval(ref)
        worst = max(worst, float(mx.abs(got[:, t0:t0 + 16] - ref).max() / mx.abs(ref).max()))
    print("tokens", T, "rel max diff", round(worst, 4), flush=True)
