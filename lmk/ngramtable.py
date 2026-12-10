"""Qwen4-family models carry an n-gram embedding table: about a third of the weights, read a few rows per
token. It can stay on SSD (research/2026-12-09-ngram-table-on-ssd, design 2026-12-09-ngram-table-on-ssd).

mlx-vlm reads a quantized table from SSD only out of a model directory prepared for it; `make_view` builds
that directory out of links, so nothing is copied and the downloaded model is left as it is."""
import json
import os
import shutil
import struct
from pathlib import Path
from typing import Optional

SETTINGS = ("auto", "ssd", "memory")
_MARKER = ".ple.ple_embedding.ngram_embedding.shards."     # mlx_vlm.models.qwen4_exp.ple_storage.PLE_MARKER
_INDEX = "model.safetensors.index.json"
_MANIFEST = "ngram-table.json"
_ITEM_BYTES = {"U32": 4, "BF16": 2, "U8": 1, "F16": 2, "F32": 4}


def _weight_map(model_dir: Path) -> dict:
    try:
        return json.loads((model_dir / _INDEX).read_text(encoding="utf-8")).get("weight_map", {})
    except (OSError, ValueError):
        return {}


def table_bytes(model_dir: Path) -> int:
    """The bytes of this model's n-gram table that lmk can leave on SSD; 0 = it has none (or a table
    stored as floats, which mlx-vlm maps from the file by itself). Reads file headers only."""
    weight_map = _weight_map(model_dir)
    keys = [k for k in weight_map if _MARKER in k]
    if not any(k.endswith(".scales") for k in keys):
        return 0
    total = 0
    for name in sorted({weight_map[k] for k in keys}):
        try:
            with (model_dir / name).open("rb") as f:
                header = json.loads(f.read(struct.unpack("<Q", f.read(8))[0]))
        except (OSError, ValueError, struct.error):
            return 0
        for k in keys:
            if weight_map[k] == name and k in header:
                size = _ITEM_BYTES.get(header[k]["dtype"], 0)
                for n in header[k]["shape"]:
                    size *= n
                total += size
    return total


def on_ssd(setting: Optional[str], weights: int, table: int, working_set: int, reserve: int) -> bool:
    """Where the table goes. Unset / auto: in memory when the whole model fits there, on SSD when only
    the rest does — the same comparison as lmk's fit check, so a model that loaded before loads the same."""
    if not table or setting == "memory":
        return False
    if setting == "ssd":
        return True
    return weights + reserve > working_set


def allow_group_size_64() -> None:
    """mlx-vlm's list of table layouts it reads from disk has group size 32 only; its reading code takes
    the group size from the manifest and reads 64 the same way (exp01: same answers, same speed).
    lmstudio-community's Qwen4-35B-A3B 4-bit is group size 64."""
    from mlx_vlm.models.qwen4_exp import ple_storage

    for bits in (1, 2, 3, 4, 5, 6, 8):
        ple_storage._QUANTIZATION_LAYOUTS.setdefault((bits, 64, "affine"), ple_storage._AFFINE_TENSORS)


def make_view(model_dir: Path, view_dir: Path) -> Path:
    """A directory mlx-vlm loads with the table left on SSD: links to everything in `model_dir`, plus
    its own index (without the table), config.json (naming the manifest) and the manifest of the
    table's byte ranges. Rebuilt on every start; costs file headers, not weights.
    Raises ValueError when mlx-vlm cannot read this table from disk."""
    from mlx_vlm.models.qwen4_exp import ple_storage

    allow_group_size_64()
    model_dir = model_dir.resolve()
    if view_dir.exists():
        shutil.rmtree(view_dir)
    view_dir.mkdir(parents=True)
    for entry in model_dir.iterdir():
        if entry.name not in ("config.json", _INDEX):
            os.symlink(entry, view_dir / entry.name, target_is_directory=entry.is_dir())
    ple_storage.build_quantized_ple_manifest(model_dir, view_dir / _MANIFEST)
    index = json.loads((model_dir / _INDEX).read_text(encoding="utf-8"))
    index["weight_map"] = {k: v for k, v in index["weight_map"].items() if _MARKER not in k}
    (view_dir / _INDEX).write_text(json.dumps(index), encoding="utf-8")
    config = json.loads((model_dir / "config.json").read_text(encoding="utf-8"))
    if not isinstance(config.get("text_config"), dict):
        raise ValueError("config.json has no text_config to name the table's manifest in")
    config["text_config"]["ple_storage"] = {"manifest": _MANIFEST, "cache_rows": 0}
    if isinstance(config.get("quantization"), dict):
        config["quantization"] = {k: v for k, v in config["quantization"].items() if _MARKER not in k}
    (view_dir / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    return view_dir
