"""Qwen4-family models carry an n-gram embedding table: about a third of the weights, read a few rows per
token. It can stay on SSD (research/2026-12-09-ngram-table-on-ssd, design 2026-12-09-ngram-table-on-ssd).

mlx-vlm reads a quantized table from SSD only out of a model directory prepared for it; `make_view` builds
that directory out of links, so nothing is copied and the downloaded model is left as it is."""
import json
import os
import re
import shutil
import struct
from pathlib import Path
from typing import Optional

SETTINGS = ("auto", "ssd", "memory")
# a table tensor: "...ngram_embedding.shards.7.weight" (lmstudio-community's Qwen4) or "...shard_7.weight" (TensorFold's Flash-Next)
_SHARD = re.compile(r"\.ple\.ple_embedding\.ngram_embedding\.shard(?:s\.|_)(\d+)\.(weight|scales|biases)$")
_TABLE = ".ple.ple_embedding.ngram_embedding."     # what mlx-vlm's loader drops when the config names a manifest
_INDEX = "model.safetensors.index.json"
_MANIFEST = "ngram-table.json"
_LAYOUT = {"weight": "U32", "scales": "BF16", "biases": "BF16"}   # mlx's affine quantization, the one layout handled here
_ITEM_BYTES = {"U32": 4, "BF16": 2}


def _weight_map(model_dir: Path) -> dict:
    try:
        return json.loads((model_dir / _INDEX).read_text(encoding="utf-8")).get("weight_map", {})
    except (OSError, ValueError):
        return {}


def _shards(model_dir: Path) -> list[dict]:
    """The table's shards in row order, each {prefix, weight / scales / biases: {file, offset, dtype, shape}}.
    [] = no table lmk can leave on SSD (none at all, or stored as floats, which mlx-vlm maps by itself).
    Reads file headers only."""
    weight_map = _weight_map(model_dir)
    found: dict[int, dict] = {}
    for key, file_name in weight_map.items():
        m = _SHARD.search(key)
        if m:
            found.setdefault(int(m.group(1)), {"prefix": key[:key.rindex(".")]})[m.group(2)] = file_name
    if not found or any(set(_LAYOUT) - set(shard) for shard in found.values()):
        return []
    headers: dict[str, tuple[int, dict]] = {}
    out = []
    for number in sorted(found):
        shard = {"prefix": found[number]["prefix"]}
        for name, dtype in _LAYOUT.items():
            file_name = found[number][name]
            if file_name not in headers:
                try:
                    with (model_dir / file_name).open("rb") as f:
                        length = struct.unpack("<Q", f.read(8))[0]
                        headers[file_name] = (8 + length, json.loads(f.read(length)))
                except (OSError, ValueError, struct.error):
                    return []
            payload, header = headers[file_name]
            info = header.get(f"{shard['prefix']}.{name}")
            if info is None or info["dtype"] != dtype or len(info["shape"]) != 2:
                return []
            shard[name] = {"file": file_name, "offset": payload + int(info["data_offsets"][0]), "dtype": dtype,
                           "shape": [int(n) for n in info["shape"]]}
        out.append(shard)
    return out


def table_bytes(model_dir: Path) -> int:
    """The bytes of this model's n-gram table that lmk can leave on SSD; 0 = nothing."""
    return sum(t["shape"][0] * t["shape"][1] * _ITEM_BYTES[t["dtype"]]
               for shard in _shards(model_dir) for name, t in shard.items() if name != "prefix")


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


def _manifest(model_dir: Path, view_dir: Path) -> dict:
    """What mlx-vlm's QuantizedMMapNGramEmbedding reads (its manifest version 2, layout safetensors_ranges).
    Written here and not by mlx-vlm's own builder: that one knows only the `shards.N` spelling."""
    config = json.loads((model_dir / "config.json").read_text(encoding="utf-8"))
    quantization = config.get("quantization_config") or config.get("quantization") or {}
    shards, row_start, layout = [], 0, None
    for shard in _shards(model_dir):
        params = quantization.get(shard["prefix"], quantization)
        this = {key: params.get(key) for key in ("bits", "group_size", "mode")}
        if this["mode"] != "affine" or not isinstance(this["bits"], int) or not isinstance(this["group_size"], int):
            raise ValueError(f"the n-gram table's quantization is not one lmk reads from SSD: {this}")
        if layout not in (None, this):
            raise ValueError("the n-gram table's shards are not all quantized the same way")
        layout = this
        rows, words = shard["weight"]["shape"]
        width = words * 32 // this["bits"]
        if words * 32 % this["bits"] or width % this["group_size"] or any(
                shard[name]["shape"] != [rows, width // this["group_size"]] for name in ("scales", "biases")):
            raise ValueError(f"the n-gram table's tensors do not have the shape of {this}: {shard['prefix']}")
        shards.append({"row_start": row_start, "row_count": rows, **{name: shard[name] for name in _LAYOUT}})
        row_start += rows
    if not shards:
        raise ValueError("this model has no n-gram table lmk can leave on SSD")
    return {"version": 2, "source_root": os.path.relpath(model_dir, view_dir), "layout": "safetensors_ranges",
            "row_width": shards[0]["weight"]["shape"][1] * 32 // layout["bits"], "row_count": row_start,
            "quantization": layout, "cache_rows": 0, "shards": shards}


def make_view(model_dir: Path, view_dir: Path) -> Path:
    """A directory mlx-vlm loads with the table left on SSD: links to everything in `model_dir`, plus
    its own index (without the table), config.json (naming the manifest) and the manifest of the
    table's byte ranges. Rebuilt on every start; costs file headers, not weights.
    Raises ValueError when this table is not one that can be read from SSD."""
    model_dir = model_dir.resolve()
    view_dir = view_dir.resolve() if view_dir.exists() else view_dir.parent.resolve() / view_dir.name
    config = json.loads((model_dir / "config.json").read_text(encoding="utf-8"))
    if not isinstance(config.get("text_config"), dict):
        raise ValueError("config.json has no text_config to name the table's manifest in")
    manifest = _manifest(model_dir, view_dir)
    allow_group_size_64()
    if view_dir.exists():
        shutil.rmtree(view_dir)
    view_dir.mkdir(parents=True)
    for entry in model_dir.iterdir():
        if entry.name not in ("config.json", _INDEX):
            os.symlink(entry, view_dir / entry.name, target_is_directory=entry.is_dir())
    (view_dir / _MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
    index = json.loads((model_dir / _INDEX).read_text(encoding="utf-8"))
    index["weight_map"] = {k: v for k, v in index["weight_map"].items() if _TABLE not in k}
    (view_dir / _INDEX).write_text(json.dumps(index), encoding="utf-8")
    config["text_config"]["ple_storage"] = {"manifest": _MANIFEST, "cache_rows": 0}
    for key in ("quantization", "quantization_config"):
        if isinstance(config.get(key), dict):
            config[key] = {k: v for k, v in config[key].items() if _TABLE not in k + "."}
    (view_dir / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    return view_dir
