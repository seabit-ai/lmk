import json
import struct

import pytest

from lmk import ngramtable, render
from lmk.modelfit import RESERVE_BYTES, ngram_table_on_ssd_bytes, why_it_does_not_fit

GB = 1024**3
SHARD = "language_model.model.layers.1.ple.ple_embedding.ngram_embedding.shards.{}"


def safetensors(path, tensors, payload):
    """A file with a real safetensors header and a sparse payload: `tensors` is name -> (dtype, shape)."""
    header, offset = {}, 0
    for name, (dtype, shape) in tensors.items():
        size = {"U32": 4, "BF16": 2}[dtype]
        for n in shape:
            size *= n
        header[name] = {"dtype": dtype, "shape": shape, "data_offsets": [offset, offset + size]}
        offset += size
    raw = json.dumps(header).encode()
    with open(path, "wb") as f:
        f.write(struct.pack("<Q", len(raw)) + raw)
        f.truncate(8 + len(raw) + max(offset, payload))


def model(tmp_path, quantized=True, other_bytes=20 * GB):
    """Two shards of 1,000 rows x 256 values at 4 bits, group size 64: 128 + 8 + 8 bytes a row."""
    tensors, weight_map = {}, {"language_model.model.embed_tokens.weight": "model-0.safetensors"}
    for i in range(2):
        tensors[SHARD.format(i) + ".weight"] = ("U32", [1000, 32]) if quantized else ("BF16", [1000, 256])
        if quantized:
            tensors[SHARD.format(i) + ".scales"] = ("BF16", [1000, 4])
            tensors[SHARD.format(i) + ".biases"] = ("BF16", [1000, 4])
    weight_map.update({name: "model-1.safetensors" for name in tensors})
    safetensors(tmp_path / "model-0.safetensors", {"language_model.model.embed_tokens.weight": ("BF16", [10, 4])}, other_bytes)
    safetensors(tmp_path / "model-1.safetensors", tensors, 0)
    (tmp_path / "model.safetensors.index.json").write_text(json.dumps({"metadata": {}, "weight_map": weight_map}))
    (tmp_path / "config.json").write_text(json.dumps({"text_config": {}, "quantization": {
        "bits": 4, "group_size": 64, "mode": "affine", **{SHARD.format(i): {"bits": 4, "group_size": 64, "mode": "affine"} for i in range(2)}}}))
    return tmp_path


def test_the_table_is_what_the_headers_say_its_tensors_weigh(tmp_path):
    assert ngramtable.table_bytes(model(tmp_path)) == 2 * 1000 * (128 + 8 + 8)


def test_both_spellings_of_a_shard_are_the_table(tmp_path, monkeypatch):
    # lmstudio-community's Qwen4 writes shards.0, TensorFold's Flash-Next shard_0; mlx-vlm's own builder reads only the first
    import test_ngramtable as here
    monkeypatch.setattr(here, "SHARD", "language_model.model.layers.1.ple.ple_embedding.ngram_embedding.shard_{}")
    m = model(tmp_path)
    assert ngramtable.table_bytes(m) == 2 * 1000 * (128 + 8 + 8)
    manifest = ngramtable._manifest(m, tmp_path / "view")
    assert [s["row_start"] for s in manifest["shards"]] == [0, 1000] and manifest["row_width"] == 256


def test_a_model_without_the_table_and_one_whose_table_is_floats_have_nothing_to_leave_on_ssd(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "model.safetensors").write_bytes(b"")
    assert ngramtable.table_bytes(tmp_path / "a") == 0          # no index at all
    (tmp_path / "b").mkdir()
    assert ngramtable.table_bytes(model(tmp_path / "b", quantized=False)) == 0   # mlx-vlm maps a float table by itself


def test_left_to_choose_the_table_goes_to_ssd_only_when_the_whole_model_does_not_fit():
    weights, table = 30 * GB, 10 * GB
    fits, too_small = 40 * GB, 30 * GB
    assert not ngramtable.on_ssd(None, weights, table, fits, RESERVE_BYTES)
    assert ngramtable.on_ssd(None, weights, table, too_small, RESERVE_BYTES)
    assert ngramtable.on_ssd("ssd", weights, table, fits, RESERVE_BYTES)
    assert not ngramtable.on_ssd("memory", weights, table, too_small, RESERVE_BYTES)
    assert not ngramtable.on_ssd("ssd", weights, 0, fits, RESERVE_BYTES)        # nothing to put there


def test_the_fit_check_counts_only_what_is_loaded(tmp_path):
    m = model(tmp_path, other_bytes=20 * GB)
    table = ngramtable.table_bytes(m)
    whole = sum(f.stat().st_size for f in m.glob("*.safetensors"))
    roomy = lambda: (whole + RESERVE_BYTES, 96 * GB)             # noqa: E731
    tight = lambda: (whole + RESERVE_BYTES - 1000, 96 * GB)      # noqa: E731 - the whole misses by less than the table
    assert ngram_table_on_ssd_bytes(m, None, roomy) == 0 and why_it_does_not_fit(m, roomy) is None
    assert ngram_table_on_ssd_bytes(m, None, tight) == table and why_it_does_not_fit(m, tight) is None
    assert ngram_table_on_ssd_bytes(m, "ssd", roomy) == table
    assert why_it_does_not_fit(m, tight, ngram_table="memory").startswith("this model does not fit this Mac.")


def test_status_says_how_much_of_the_model_is_not_in_memory_and_who_decided():
    status = {"model": {"id": "m", "context_length": 1000, "ngram_table_on_ssd_bytes": int(10.7 * GB), "ngram_table_auto": True,
                        "mac_memory_gb": 96},
              "memory": {"pressure": "normal", "free_percent": 60, "total_bytes": 96 * GB, "lmk_gpu_bytes": int(19.6 * GB)}}
    text = render.status_block(status, "u")
    assert "lmk holds 19.6 GB · 10.7 GB of the model stays on SSD (its n-gram table; automatic for a 96 GB Mac)" in text
    status["model"]["ngram_table_auto"] = False
    assert "10.7 GB of the model stays on SSD (its n-gram table; set in config)" in render.status_block(status, "u")
    status["model"]["ngram_table_on_ssd_bytes"] = 0
    assert "stays on SSD" not in render.status_block(status, "u")


def test_the_view_links_the_model_and_names_a_manifest_without_the_table_in_its_index(tmp_path):
    pytest.importorskip("mlx_vlm")
    (tmp_path / "model").mkdir()
    m = model(tmp_path / "model", other_bytes=1000)
    (m / "tokenizer-compat").mkdir()
    (m / "tokenizer-compat" / "vocab.json").write_text("{}")
    view = ngramtable.make_view(m, tmp_path / "view")
    assert (view / "model-1.safetensors").is_symlink() and (view / "tokenizer-compat" / "vocab.json").exists()
    index = json.loads((view / "model.safetensors.index.json").read_text())
    assert list(index["weight_map"]) == ["language_model.model.embed_tokens.weight"]
    config = json.loads((view / "config.json").read_text())
    assert config["text_config"]["ple_storage"] == {"manifest": "ngram-table.json", "cache_rows": 0}
    assert set(config["quantization"]) == {"bits", "group_size", "mode"}
    manifest = json.loads((view / "ngram-table.json").read_text())
    assert (manifest["row_count"], manifest["row_width"], manifest["quantization"]["group_size"]) == (2000, 256, 64)
    assert json.loads((m / "config.json").read_text())["text_config"] == {}     # the downloaded model is left as it was
    ngramtable.make_view(m, tmp_path / "view")                                    # a second start rebuilds it
