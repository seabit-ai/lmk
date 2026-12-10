"""Does mlx compute with this build's 3-bit tensors what their dequantized values say? GPU quantized_matmul vs CPU float matmul."""
import json, sys
from pathlib import Path
import mlx.core as mx
S = Path(sys.argv[1]); m = json.loads((S / "model.safetensors.index.json").read_text())["weight_map"]
def t(prefix):
    a = mx.load(str(S / m[prefix + ".weight"]))
    return a[prefix + ".weight"], a[prefix + ".scales"], a[prefix + ".biases"]
mx.random.seed(0)
for prefix, pick in (("language_model.model.layers.5.linear_attn.out_proj", None),
                     ("language_model.model.layers.5.mlp.shared_expert.gate_proj", None),
                     ("language_model.model.layers.5.mlp.switch_mlp.gate_proj", 7),
                     ("language_model.model.layers.5.mlp.switch_mlp.down_proj", 300),
                     ("language_model.lm_head", None)):
    w, s, b = t(prefix)
    if pick is not None: w, s, b = w[pick], s[pick], b[pick]
    width = w.shape[-1] * 32 // 3
    x = mx.random.normal((4, width)).astype(mx.bfloat16)
    got = mx.quantized_matmul(x, w, s, b, transpose=True, group_size=32, bits=3).astype(mx.float32)
    with mx.stream(mx.cpu):
        dense = mx.dequantize(w, s, b, group_size=32, bits=3).astype(mx.float32)
        ref = x.astype(mx.float32) @ dense.T
        mx.eval(ref)
    rel = float(mx.abs(got - ref).max() / mx.abs(ref).max())
    print(prefix.split("layers.5.")[-1], tuple(w.shape), "rel max diff", round(rel, 5), "weight absmax", round(float(mx.abs(dense).max()), 3), "std", round(float(dense.std()), 4), flush=True)
