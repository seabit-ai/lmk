"""exp03: `lmk serve`, or mlx-vlm's directory preparation, with two changes made in the process:
group size 64 in mlx-vlm's list of on-disk table layouts (as exp01; this build is group size 32 and does not
need it), and lmk's fit check counting only the weights that are loaded — the prepared directory hard-links
every weight file, table included, and lmk sums file sizes. usage: serve.py | serve.py prepare <model dir> <new dir>"""
import json
import runpy
import sys

from mlx_vlm.models.qwen4_exp import ple_storage

for bits in (1, 2, 3, 4, 5, 6, 8):
    ple_storage._QUANTIZATION_LAYOUTS[(bits, 64, "affine")] = ple_storage._AFFINE_TENSORS
if len(sys.argv) == 4 and sys.argv[1] == "prepare":
    print(ple_storage.prepare_external_ple_model(sys.argv[2], sys.argv[3]))
else:
    from lmk import modelfit

    def loaded_weights_bytes(model_dir):
        total = sum(f.stat().st_size for f in model_dir.glob("*.safetensors"))
        index = model_dir / "model.safetensors.index.json"
        if index.exists():
            total -= int(json.loads(index.read_text()).get("metadata", {}).get("external_ple_bytes", 0))
        return total

    modelfit.weights_bytes = loaded_weights_bytes
    sys.argv = ["lmk", "serve"]
    runpy.run_module("lmk", run_name="__main__")
