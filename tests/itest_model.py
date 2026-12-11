"""Which model the integration tests load: LMK_ITEST_MODEL (a directory), else the
model lmk itself is configured to serve, found the way lmk finds it.
LMK_ITEST_KV_BITS=8|4 runs the same acceptance with a quantized KV cache (`model.kv_cache_bits`).
LMK_ITEST_DRAFT=<dir> runs it with that draft model loaded (`model.speculative_decoding: true`).
LMK_ITEST_NGRAM_TABLE=ssd runs it with the model's n-gram table left on SSD (`model.ngram_table: ssd`).
LMK_ITEST_PROJECTION=<file> runs it with that vector projected out (`model.experimental_speed_projection`)."""
import os
from pathlib import Path

import pytest


def kv_cache_bits() -> int:
    return int(os.environ.get("LMK_ITEST_KV_BITS") or 16)


def draft_path():
    return Path(os.environ["LMK_ITEST_DRAFT"]) if os.environ.get("LMK_ITEST_DRAFT") else None


def ngram_table(view_parent: Path) -> dict:
    """MlxEngine's two arguments for LMK_ITEST_NGRAM_TABLE=ssd; {} otherwise."""
    if os.environ.get("LMK_ITEST_NGRAM_TABLE") != "ssd":
        return {}
    from lmk.ngramtable import table_bytes

    table = table_bytes(model_dir())
    assert table, "LMK_ITEST_NGRAM_TABLE=ssd, but this model has no n-gram table lmk can leave on SSD"
    return {"ngram_table_view": view_parent / "model-view", "ngram_table_on_ssd_bytes": table}


def projection() -> dict:
    """MlxEngine's argument for LMK_ITEST_PROJECTION; {} otherwise."""
    path = os.environ.get("LMK_ITEST_PROJECTION")
    return {"projection_path": Path(path)} if path else {}


def model_dir() -> Path:
    if os.environ.get("LMK_ITEST_MODEL"):
        return Path(os.environ["LMK_ITEST_MODEL"])
    from lmk.config import load_config
    from lmk.models import ModelNotDownloaded, resolve_model

    try:
        return resolve_model(load_config().model.source).path
    except (ModelNotDownloaded, FileNotFoundError) as e:
        pytest.skip(f"no model to test with: {e} (run `lmk pull`, or set LMK_ITEST_MODEL)")
