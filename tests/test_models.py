import json

import pytest

from lmk.config import ModelSource
from lmk.models import missing_weight_files, native_context_length, resolve_model


def test_a_local_directory_resolves_to_itself_without_a_revision(tmp_path):
    resolved = resolve_model(ModelSource("path", str(tmp_path)))
    assert resolved.path == tmp_path and resolved.revision is None


def test_a_missing_local_directory_is_named(tmp_path):
    with pytest.raises(FileNotFoundError, match="model.path does not exist"):
        resolve_model(ModelSource("path", str(tmp_path / "nope")))


def test_missing_shards_are_found_from_the_weight_index(tmp_path):
    (tmp_path / "model.safetensors.index.json").write_text(json.dumps(
        {"weight_map": {"a": "model-00001-of-00002.safetensors", "b": "model-00002-of-00002.safetensors"}}))
    (tmp_path / "model-00001-of-00002.safetensors").write_bytes(b"x")
    assert missing_weight_files(tmp_path) == ["model-00002-of-00002.safetensors"]
    (tmp_path / "model-00002-of-00002.safetensors").write_bytes(b"x")
    assert missing_weight_files(tmp_path) == []


def test_a_single_file_model_needs_no_index(tmp_path):
    assert missing_weight_files(tmp_path) == ["*.safetensors"]
    (tmp_path / "model.safetensors").write_bytes(b"x")
    assert missing_weight_files(tmp_path) == []


def test_native_context_length_prefers_text_config(tmp_path):
    (tmp_path / "config.json").write_text(json.dumps(
        {"max_position_embeddings": 4096, "text_config": {"max_position_embeddings": 262144}}))
    assert native_context_length(tmp_path) == 262144
    (tmp_path / "config.json").write_text(json.dumps({"max_position_embeddings": 32768}))
    assert native_context_length(tmp_path) == 32768
    assert native_context_length(tmp_path / "nope") is None


def hf_cache(tmp_path, monkeypatch, repo="org/Some-Model", commit="abc123", shards=("model.safetensors",)):
    import huggingface_hub.constants as constants

    monkeypatch.setattr(constants, "HF_HUB_CACHE", str(tmp_path / "hub"))
    repo_dir = tmp_path / "hub" / ("models--" + repo.replace("/", "--"))
    (repo_dir / "refs").mkdir(parents=True)
    (repo_dir / "refs" / "main").write_text(commit)
    if shards is not None:
        snapshot = repo_dir / "snapshots" / commit
        snapshot.mkdir(parents=True)
        for shard in shards:
            (snapshot / shard).write_bytes(b"x")
    return repo_dir


def test_a_downloaded_hf_model_resolves_to_its_snapshot_and_commit(tmp_path, monkeypatch):
    repo_dir = hf_cache(tmp_path, monkeypatch)
    resolved = resolve_model(ModelSource("repo", "org/Some-Model"))
    assert resolved.path == repo_dir / "snapshots" / "abc123" and resolved.revision == "abc123"


def test_a_repo_that_was_only_looked_at_is_not_downloaded(tmp_path, monkeypatch):
    """What LM Studio leaves in the HF cache: refs/main, no snapshot."""
    from lmk.models import ModelNotDownloaded

    hf_cache(tmp_path, monkeypatch, shards=None)
    with pytest.raises(ModelNotDownloaded, match="not downloaded"):
        resolve_model(ModelSource("repo", "org/Some-Model"))
    with pytest.raises(ModelNotDownloaded, match="not downloaded"):
        resolve_model(ModelSource("repo", "never/heard-of-it"))


def test_an_interrupted_download_is_reported_as_incomplete(tmp_path, monkeypatch):
    from lmk.models import ModelNotDownloaded

    repo_dir = hf_cache(tmp_path, monkeypatch, shards=("model-00001-of-00002.safetensors",))
    (repo_dir / "snapshots" / "abc123" / "model.safetensors.index.json").write_text(json.dumps(
        {"weight_map": {"a": "model-00001-of-00002.safetensors", "b": "model-00002-of-00002.safetensors"}}))
    with pytest.raises(ModelNotDownloaded, match=r"download incomplete \(1 weight file"):
        resolve_model(ModelSource("repo", "org/Some-Model"))


def test_finding_a_model_does_not_go_through_the_function_mlx_engine_disables(tmp_path, monkeypatch):
    import huggingface_hub

    def sabotaged(*args, **kwargs):
        raise RuntimeError("Cannot proceed without downloading from huggingface")

    monkeypatch.setattr(huggingface_hub, "snapshot_download", sabotaged)
    hf_cache(tmp_path, monkeypatch)
    assert resolve_model(ModelSource("repo", "org/Some-Model")).revision == "abc123"


def test_the_readme_models_table_is_the_tested_list():
    from pathlib import Path

    from lmk.models import tested_models_markdown

    readme = (Path(__file__).resolve().parent.parent / "README.md").read_text()
    assert tested_models_markdown() in readme, "README.md 'Models' table is out of date: paste tested_models_markdown()"


def test_every_tested_model_has_its_own_page():
    from pathlib import Path

    from lmk.models import TESTED_MODELS

    for name in TESTED_MODELS:
        page = Path(__file__).resolve().parent.parent / "docs" / "models" / f"{name}.md"
        assert page.exists(), f"docs/models/{name}.md is missing: every tested model gets a page"
        text = page.read_text()
        for heading in ("## Fits", "## Speed", "## Recommended configuration", "## Thinking", "## Known issues", "## Tested", "## Not tested"):
            assert heading in text, f"{page.name} lacks '{heading}'"
        from lmk.models import smallest_mac_gb
        assert f"| needs at least (expected, not tested) | {smallest_mac_gb(TESTED_MODELS[name])} GB" in text, \
            f"{page.name}: the smallest-Mac row disagrees with smallest_mac_gb()"


def test_models_are_grouped_by_the_smallest_mac_with_a_useful_context():
    from lmk.models import TESTED_MODELS, context_on, smallest_mac_gb, tested_models_markdown

    m122 = TESTED_MODELS["qwen3.5-122b-a10b-4bit"]
    assert context_on(m122, 96) == 165_888                  # measured on our 96 GB Mac wins over the formula
    assert context_on(m122, 64) == 0 and smallest_mac_gb(m122) == 96
    m27 = TESTED_MODELS["qwen3.8-27b-4bit"]
    assert context_on(m27, 96) == 262_144 and context_on(m27, 24) < 32_768 and smallest_mac_gb(m27) == 32
    md = tested_models_markdown()
    assert md.index("### Needs at least 32 GB") < md.index("### Needs at least 48 GB") < md.index("### Needs at least 96 GB")
    assert "| ctx size on 32 GB / 48 GB / 64 GB / 96 GB / 128 GB |" in md   # up to where every model in the group maxes out (Qwen4: 1M at 128 GB)
    assert "| 122k (85k at 16-bit) / 262k (223k at 16-bit) / 262k / 262k / 262k tokens |" in md   # the 8-bit recommendation, and what 16-bit gives
    assert md.rstrip().endswith("Its page says what the setting costs.")
    assert "| 165k / 262k tokens |" in md                                # 96 GB measured, 128 GB from the formula


def test_automatic_kv_cache_bits_is_16_from_96_gb_up_and_8_below_where_8_was_tested():
    from lmk.models import TESTED_MODELS, auto_kv_cache_bits, mac_memory_gb

    tested8 = TESTED_MODELS["qwen3.8-27b-4bit"]
    assert [auto_kv_cache_bits(gb, tested8) for gb in (16, 32, 48, 64, 96, 128, 192)] == [8, 8, 8, 8, 16, 16, 16]
    assert auto_kv_cache_bits(64, TESTED_MODELS["qwen3.8-27b-8bit"]) == 16     # never run at 8 bits
    assert auto_kv_cache_bits(32, None) == 16                                  # not a tested model
    assert [mac_memory_gb(gb * 1024**3) for gb in (36, 64, 96)] == [36, 64, 96]  # hw.memsize is whole GiB


def test_the_table_uses_the_automatic_kv_cache_bits_for_each_mac_size():
    from lmk.models import TESTED_MODELS, context_on

    m27 = TESTED_MODELS["qwen3.8-27b-4bit"]
    assert context_on(m27, 32) == context_on(m27, 32, 8) > context_on(m27, 32, 16)
    assert context_on(m27, 128) == context_on(m27, 128, 16)


def _draft_in_cache(tmp_path, monkeypatch, complete=True):
    import huggingface_hub.constants as constants
    monkeypatch.setattr(constants, "HF_HUB_CACHE", str(tmp_path))
    repo_dir = tmp_path / "models--seabit-ai--Qwen3.8-27B-MTP-draft"
    (repo_dir / "refs").mkdir(parents=True, exist_ok=True)
    (repo_dir / "refs" / "main").write_text("d1")
    snap = repo_dir / "snapshots" / "d1"
    snap.mkdir(parents=True, exist_ok=True)
    (snap / "config.json").write_text('{"model_type": "qwen3_5_mtp"}')
    if complete:
        (snap / "model.safetensors").write_bytes(b"w")
    return snap


def test_the_27b_has_a_draft_and_other_sources_have_none(tmp_path, monkeypatch):
    from lmk.models import DraftNotDownloaded, draft_repo_for, resolve_draft
    assert draft_repo_for(ModelSource("name", "qwen3.8-27b-4bit")) == "seabit-ai/Qwen3.8-27B-DFlash2-4bit"   # the page's default
    assert draft_repo_for(ModelSource("name", "qwen3.8-27b-4bit"), "mtp") == "seabit-ai/Qwen3.8-27B-MTP-draft"
    assert draft_repo_for(ModelSource("name", "qwen3.8-27b-8bit")) == "seabit-ai/Qwen3.8-27B-MTP-draft"       # measured with mtp only
    assert draft_repo_for(ModelSource("name", "gemma-4-e4b-4bit")) is None
    assert draft_repo_for(ModelSource("repo", "org/Some-Model")) is None
    assert resolve_draft(ModelSource("repo", "org/Some-Model")) is None
    monkeypatch.setattr("huggingface_hub.constants.HF_HUB_CACHE", str(tmp_path))
    with pytest.raises(DraftNotDownloaded, match="seabit-ai/Qwen3.8-27B-MTP-draft is not downloaded"):
        resolve_draft(ModelSource("name", "qwen3.8-27b-4bit"), "mtp")
    _draft_in_cache(tmp_path, monkeypatch, complete=False)
    with pytest.raises(DraftNotDownloaded):
        resolve_draft(ModelSource("name", "qwen3.8-27b-4bit"), "mtp")
    snap = _draft_in_cache(tmp_path, monkeypatch)
    assert resolve_draft(ModelSource("name", "qwen3.8-27b-4bit"), "mtp") == snap


def test_a_repo_model_downloads_a_draft_only_when_draft_weights_names_one(tmp_path, monkeypatch):
    from lmk.models import DraftNotDownloaded, draft_repo_for, resolve_draft

    repo_model = ModelSource("repo", "org/Some-Model")
    assert draft_repo_for(repo_model, None, None) is None                       # the model's own head: in its files
    assert draft_repo_for(repo_model, None, "model") is None
    assert draft_repo_for(repo_model, None, "./drafts/mtp") is None             # a folder is on this disk already
    assert draft_repo_for(repo_model, None, "official") == "seabit-ai/Qwen3.8-27B-MTP-draft"
    assert draft_repo_for(repo_model, None, "org/Some-Draft") == "org/Some-Draft"
    assert draft_repo_for(ModelSource("path", "/m"), None, "official") == "seabit-ai/Qwen3.8-27B-MTP-draft"
    import huggingface_hub.constants as constants
    monkeypatch.setattr(constants, "HF_HUB_CACHE", str(tmp_path))  # not this Mac's real cache
    with pytest.raises(DraftNotDownloaded, match="seabit-ai/Qwen3.8-27B-MTP-draft is not downloaded"):
        resolve_draft(repo_model, None, "official")
    snap = _draft_in_cache(tmp_path, monkeypatch)
    assert resolve_draft(repo_model, None, "official") == snap


def test_lmk_up_recommends_by_memory_alone_the_27b_from_32_gb_and_a_gemma_below():
    """Design 2026-12-07-first-run §D. Nothing below 96 GB was measured: the line is the engine's memory formula."""
    from lmk.models import models_that_fit, recommended_model, recommended_on

    assert [recommended_model(gb) for gb in (8, 16, 18, 24, 32, 36, 96, 512)] == [
        None, "gemma-4-e4b-4bit", "gemma-4-e4b-4bit", "gemma-4-26b-a4b-4bit",
        "qwen3.8-27b-4bit", "qwen3.8-27b-4bit", "qwen3.8-27b-4bit", "qwen3.8-27b-4bit"]
    assert models_that_fit(8) == [] and models_that_fit(16) == ["gemma-4-e4b-4bit"]
    assert models_that_fit(24) == ["gemma-4-26b-a4b-4bit", "gemma-4-e4b-4bit"]
    assert (recommended_on("gemma-4-e4b-4bit"), recommended_on("gemma-4-26b-a4b-4bit"), recommended_on("qwen3.8-27b-4bit"),
            recommended_on("qwen3.8-27b-8bit")) == ("16 GB", "24 GB", "32 GB and up", "")


def test_the_list_says_whether_a_model_is_on_this_mac_already(tmp_path, monkeypatch):
    from lmk.models import download_state

    monkeypatch.setattr("huggingface_hub.constants.HF_HUB_CACHE", str(tmp_path))
    assert download_state("org/m") == "not downloaded"
    snapshot = tmp_path / "models--org--m" / "snapshots" / "abc"
    snapshot.mkdir(parents=True)
    (tmp_path / "models--org--m" / "refs").mkdir()
    (tmp_path / "models--org--m" / "refs" / "main").write_text("abc")
    (snapshot / "model.safetensors.index.json").write_text(json.dumps({"weight_map": {"a": "model-1.safetensors"}}))
    assert download_state("org/m") == "partly downloaded"
    (snapshot / "model-1.safetensors").write_text("x")
    assert download_state("org/m") == "downloaded"


def test_the_list_is_in_the_order_we_wrote_not_a_ranking_and_the_recommended_model_is_always_a_row():
    """Design 2026-12-08-model-list: what is new on top (owner's order); the recommendation is a mark of its own;
    the 27B's other bit widths are one line under the list, still pickable by name."""
    from lmk.models import (LIST_ORDER, MAC_MEMORY_SIZES_GB, OTHER_BIT_WIDTHS, TESTED_MODELS, models_that_fit,
                            other_bit_widths_that_fit, recommended_model)

    folded = [o for others in OTHER_BIT_WIDTHS.values() for o in others]
    listed = sorted(n for n, m in TESTED_MODELS.items() if m.listed)
    assert sorted(list(LIST_ORDER) + folded) == listed, "every listed tested model is a row or a folded bit width"
    assert models_that_fit(96)[:2] == ["qwen4-35b-a3b-4bit", "qwen3.8-27b-4bit"]
    assert models_that_fit(32)[:2] == ["qwen4-35b-a3b-4bit", "qwen3.8-27b-4bit"]   # Qwen4: its table on SSD there
    assert "qwen4-35b-a3b-4bit" not in models_that_fit(24)
    for gb in MAC_MEMORY_SIZES_GB:
        assert recommended_model(gb) is None or recommended_model(gb) in models_that_fit(gb)
    assert other_bit_widths_that_fit(32) == {"qwen3.8-27b-4bit": ["qwen3.8-27b-5bit"]}
    assert other_bit_widths_that_fit(24) == {}



def test_a_model_listed_with_its_table_on_ssd_is_grouped_by_what_fits_that_way():
    from lmk.models import TESTED_MODELS, context_on, models_that_fit, smallest_mac_gb, table_on_ssd

    m = TESTED_MODELS["qwen3.8-flash-next-oq4e"]
    assert smallest_mac_gb(m) == 96 and context_on(m, 96) == 72_448     # measured (NGT exp06)
    assert context_on(m, 64) == 0 and "qwen3.8-flash-next-oq4e" not in models_that_fit(64)
    assert table_on_ssd(m, 128) and context_on(m, 128) == m.max_context  # whole, it would have 5k tokens there
    assert not table_on_ssd(m, 192) and context_on(m, 192) == m.max_context
    q4 = TESTED_MODELS["qwen4-35b-a3b-4bit"]     # owner, 2026-12-10: 32 GB Macs get it, table on SSD by itself
    assert table_on_ssd(q4, 32) and smallest_mac_gb(q4) == 32 and context_on(q4, 32) >= 32_768
    assert not any(table_on_ssd(q4, gb) for gb in (48, 64, 96)) and context_on(q4, 48) == 129_024


def test_the_chooser_shows_what_a_model_with_its_table_on_ssd_holds_in_memory():
    from lmk.render import model_choices

    text = model_choices(["qwen3.8-flash-next-oq4e"], 96, "a 96 GB Mac", {}, None)
    assert " 76G " in text and "108G download, 32G of it stays on SSD" in text
    assert " 108G " in model_choices(["qwen3.8-flash-next-oq4e"], 192, "a 192 GB Mac", {}, None)
