"""exp01: `lmk serve`, or mlx-vlm's directory preparation, with group size 64 added to mlx-vlm's list of
on-disk table layouts. usage: serve.py | serve.py prepare <model dir> <new dir>"""
import runpy
import sys

from mlx_vlm.models.qwen4_exp import ple_storage

for bits in (1, 2, 3, 4, 5, 6, 8):
    ple_storage._QUANTIZATION_LAYOUTS[(bits, 64, "affine")] = ple_storage._AFFINE_TENSORS
if len(sys.argv) == 4 and sys.argv[1] == "prepare":
    print(ple_storage.prepare_external_ple_model(sys.argv[2], sys.argv[3]))
else:
    sys.argv = ["lmk", "serve"]
    runpy.run_module("lmk", run_name="__main__")
