"""Refuse a model whose weights alone do not fit this Mac (design memory-guard §D).

Only the weights that are loaded are compared: an n-gram table lmk leaves on SSD (lmk.ngramtable) does not count. A model that fits but leaves little room has its
context lowered by the engine, and `lmk status` says so. There is no override: a
switch that turns a guard off gets turned off."""
from pathlib import Path
from typing import Callable, Optional

from lmk.render import human_bytes

# The reserve mlx-engine's own context fit keeps free (context_fit.py: "The fixed 3 GiB
# reserve covers the largest measured residual between this formula and actual prefill peaks").
RESERVE_BYTES = 3 * 1024**3


def weights_bytes(model_dir: Path) -> int:
    return sum(f.stat().st_size for f in model_dir.glob("*.safetensors"))


def gpu_working_set_bytes() -> tuple[int, int]:
    """(what macOS lets the GPU use, installed memory). Reads the device; loads no model."""
    import mlx.core as mx

    info = mx.device_info()
    return int(info["max_recommended_working_set_size"]), int(info["memory_size"])


def ngram_table_on_ssd_bytes(model_dir: Path, setting: Optional[str] = None,
                             device: Callable[[], tuple[int, int]] = gpu_working_set_bytes) -> int:
    """The bytes of the model's n-gram table lmk leaves on SSD with this model.ngram_table setting
    (None = auto) on this Mac; 0 = the table is loaded with the rest, or the model has none."""
    from lmk import ngramtable

    table = ngramtable.table_bytes(model_dir)
    if not table or setting == "memory":
        return 0
    return table if ngramtable.on_ssd(setting, weights_bytes(model_dir), table, device()[0], RESERVE_BYTES) else 0


def why_it_does_not_fit(model_dir: Path, device: Callable[[], tuple[int, int]] = gpu_working_set_bytes,
                        ngram_table: Optional[str] = None) -> Optional[str]:
    return why_bytes_do_not_fit(weights_bytes(model_dir) - ngram_table_on_ssd_bytes(model_dir, ngram_table, device), device)


def why_bytes_do_not_fit(weights: int, device: Callable[[], tuple[int, int]] = gpu_working_set_bytes) -> Optional[str]:
    """The same comparison from a size alone — the download's, before anything is downloaded."""
    working_set, installed = device()
    if weights + RESERVE_BYTES <= working_set:
        return None
    return ("this model does not fit this Mac.\n"
            f"  it needs about {human_bytes(weights)} for its weights; this Mac can give a model {human_bytes(working_set)}\n"
            f"  (macOS keeps the rest of the {human_bytes(installed)} for everything else, and lmk leaves "
            f"{human_bytes(RESERVE_BYTES)} of headroom).\n"
            "  Pick a smaller model:  lmk up --choose")
