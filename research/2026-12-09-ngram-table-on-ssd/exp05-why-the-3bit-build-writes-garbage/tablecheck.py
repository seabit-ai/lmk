"""Compare rows read from SSD through lmk's view with the same rows dequantized from the weight file by mlx."""
import json, sys, tempfile
from pathlib import Path
import numpy as np
import mlx.core as mx
from lmk import ngramtable
from mlx_vlm.models.qwen4_exp.ple_storage import QuantizedMMapNGramEmbedding

model = Path(sys.argv[1])
view = ngramtable.make_view(model, Path(tempfile.mkdtemp()) / "view")
manifest = json.loads((view / "ngram-table.json").read_text())
table = QuantizedMMapNGramEmbedding(view / "ngram-table.json")
q = manifest["quantization"]
rng = np.random.default_rng(0)
worst = 0.0
for shard_no in (0, 1, 63, 127):
    shard = manifest["shards"][shard_no]
    prefix = [s for s in ngramtable._shards(model)][shard_no]["prefix"]
    arrays = mx.load(str(model / shard["weight"]["file"]))
    local = np.sort(rng.integers(0, shard["row_count"], 5))
    idx = mx.array(local)
    ref = mx.dequantize(arrays[prefix + ".weight"][idx], arrays[prefix + ".scales"][idx], arrays[prefix + ".biases"][idx],
                        group_size=q["group_size"], bits=q["bits"])
    got = table(local + shard["row_start"])
    diff = float(mx.abs(ref.astype(mx.float32) - got.astype(mx.float32)).max())
    worst = max(worst, diff)
    print(shard_no, prefix[-28:], "max abs diff", diff, "ref absmax", float(mx.abs(ref.astype(mx.float32)).max()), ref.dtype, got.dtype, got.shape)
print("worst", worst)
