import yaml

from lmk.config import ModelSource, RequestsConfig, load_config
import pytest

from lmk.configfiles import CannotEditConfig, _home_for_humans, example_text, refresh_example, seed_config, set_model_name
from lmk.models import TESTED_MODELS


def test_the_default_home_is_written_as_tilde_for_humans(monkeypatch):
    monkeypatch.delenv("LMK_HOME", raising=False)
    assert _home_for_humans() == "~/.lmk"
    monkeypatch.setenv("LMK_HOME", "/tmp/elsewhere")
    assert _home_for_humans() == "/tmp/elsewhere"


def test_seed_is_a_real_config_with_every_value_written_out_and_is_never_overwritten(tmp_path, monkeypatch):
    monkeypatch.setenv("LMK_HOME", str(tmp_path))
    path = tmp_path / "config.yaml"
    assert seed_config(path) is True
    doc = yaml.safe_load(path.read_text())
    assert set(doc) == {"model", "listen", "cache", "requests", "log"}          # nothing commented away
    assert doc["model"] == {"name": "qwen3.8-27b-4bit", "kv_cache_bits": "auto"} and doc["listen"] == {"host": "127.0.0.1", "port": 1235}
    assert doc["cache"] == {"dir": f"{tmp_path}/cache", "max_size": "200G"} and doc["log"] == {"dir": f"{tmp_path}/logs"}
    assert doc["requests"] == {"max_parallel": 2, "max_queue": 16, "max_wait_seconds": 600}
    assert load_config(path).model.kv_cache_bits_auto        # chosen by the Mac's memory, not pinned for every new user
    path.write_text("listen: {port: 9}\n")
    assert seed_config(path) is False
    assert path.read_text() == "listen: {port: 9}\n"


def test_example_is_a_real_config_with_the_defaults_and_the_default_models_recommendation(tmp_path, monkeypatch):
    """The example loads as it is (so a misspelt key would fail here, not on the user's Mac); its values are
    the defaults, except the two the 27B page recommends (owner, 2026-09-24: "default + 27B")."""
    monkeypatch.setenv("LMK_HOME", str(tmp_path))
    example = tmp_path / "config.yaml.example"
    example.write_text(example_text())
    cfg = load_config(example)
    assert cfg.model.source == ModelSource("name", "qwen3.8-27b-4bit")
    assert (cfg.model.reasoning_effort, cfg.model.kv_cache_bits_auto, cfg.model.speculative_decoding) == ("low", True, True)
    assert (cfg.model.thinking, cfg.model.context_length, cfg.model.draft_tokens) == (None, None, None)
    assert (cfg.host, cfg.port) == ("127.0.0.1", 1235)
    assert (cfg.cache_dir, cfg.cache_max_bytes, cfg.log_dir) == (tmp_path / "cache", 200 * 1024**3, tmp_path / "logs")
    assert cfg.requests == RequestsConfig(2, 16, 600)


def test_example_shows_every_tested_model_and_the_other_ways_of_naming_one_as_commented_lines():
    text = example_text()
    for name in TESTED_MODELS:
        assert f"  # name: {name}\n" in text, name          # the line alone: sizes and speeds live on the model page
    for needle in ("# kv_cache_bits: 16 ", "# kv_cache_bits: 8 ", "# repo: ", "# path: ~/.lmstudio/models/", "# thinking: false", "# reasoning_effort: ", "# port: ",
                   "# max_parallel: "):
        assert needle in text, needle


def test_example_is_rewritten_only_when_its_content_differs(tmp_path):
    cfg = tmp_path / "config.yaml"
    example = tmp_path / "config.yaml.example"
    assert refresh_example(cfg) is True
    assert refresh_example(cfg) is False
    example.write_text("# from an older lmk\n")
    assert refresh_example(cfg) is True
    assert example.read_text() == example_text()


def test_the_seed_names_the_model_chosen_for_this_mac(tmp_path, monkeypatch):
    monkeypatch.setenv("LMK_HOME", str(tmp_path))
    path = tmp_path / "config.yaml"
    seed_config(path, "gemma-4-e4b-4bit")
    assert load_config(path).model.source == ModelSource("name", "gemma-4-e4b-4bit")


def test_choosing_again_changes_the_one_line_that_names_the_model_and_nothing_else(tmp_path, monkeypatch):
    monkeypatch.setenv("LMK_HOME", str(tmp_path))
    path = tmp_path / "config.yaml"
    seed_config(path)
    before = path.read_text().splitlines()
    set_model_name(path, "gemma-4-e4b-4bit")
    after = path.read_text().splitlines()
    changed = [(a, b) for a, b in zip(before, after) if a != b]
    assert len(before) == len(after) and len(changed) == 1 and changed[0][1] == "  name: gemma-4-e4b-4bit"

    path.write_text("# mine\nmodel:\n  # name: qwen3.8-27b-4bit\n  repo: org/some-model   # a try\n  thinking: false\nlisten:\n  port: 9\n")
    set_model_name(path, "gemma-4-e4b-4bit")
    assert path.read_text() == "# mine\nmodel:\n  # name: qwen3.8-27b-4bit\n  name: gemma-4-e4b-4bit\n  thinking: false\nlisten:\n  port: 9\n"

    path.write_text("listen:\n  port: 9\n")                       # no model section: the default model was in use
    set_model_name(path, "gemma-4-e4b-4bit")
    assert load_config(path).model.source == ModelSource("name", "gemma-4-e4b-4bit") and load_config(path).port == 9


def test_a_config_lmk_cannot_edit_by_text_is_left_exactly_as_it_was(tmp_path, monkeypatch):
    monkeypatch.setenv("LMK_HOME", str(tmp_path))
    path = tmp_path / "config.yaml"
    path.write_text("model: {path: /somewhere}\n")
    with pytest.raises(CannotEditConfig):
        set_model_name(path, "gemma-4-e4b-4bit")
    assert path.read_text() == "model: {path: /somewhere}\n"


@pytest.fixture
def mac():
    from lmk.memory import MemoryReading, get_current_memory, set_current_memory

    class Fixed:
        def __init__(self, gb): self.gb = gb
        def read(self): return MemoryReading("normal", 80, self.gb * 1024**3)

    before = get_current_memory()
    yield lambda gb: set_current_memory(Fixed(gb))
    set_current_memory(before)


def test_choosing_a_model_with_an_ngram_table_writes_where_the_table_goes_and_why(tmp_path, mac):
    """Owner, 2026-12-10: the choice is written into config.yaml with its reason, not left to a default
    nobody sees."""
    from lmk.config import load_config

    mac(32)
    path = tmp_path / "a" / "config.yaml"
    seed_config(path, "qwen4-35b-a3b-4bit")
    line = next(l for l in path.read_text().splitlines() if l.strip().startswith("ngram_table:"))
    assert line.startswith("  ngram_table: ssd ") and "12 GB lookup table is read from SSD" in line
    assert "whole model (32 GB) would leave no room for a conversation on this 32 GB Mac" in line
    model = load_config(path).model
    assert (model.ngram_table, model.ngram_table_auto) == ("ssd", False)

    mac(96)
    path = tmp_path / "b" / "config.yaml"
    seed_config(path, "qwen4-35b-a3b-4bit")
    line = next(l for l in path.read_text().splitlines() if l.strip().startswith("ngram_table:"))
    assert line.startswith("  ngram_table: memory ") and "the whole model (32 GB) is loaded on this 96 GB Mac" in line

    path = tmp_path / "c" / "config.yaml"
    seed_config(path, "qwen3.8-27b-4bit")       # no such table: no line
    assert not any(l.strip().startswith("ngram_table:") for l in path.read_text().splitlines())


def test_choosing_again_replaces_the_table_line_with_the_new_models(tmp_path, mac):
    mac(96)
    path = tmp_path / "config.yaml"
    seed_config(path, "qwen4-35b-a3b-4bit")
    set_model_name(path, "qwen3.8-flash-next-oq4e")
    lines = path.read_text().splitlines()
    table = [l for l in lines if l.strip().startswith("ngram_table:")]
    assert len(table) == 1 and table[0].startswith("  ngram_table: ssd ") and "32 GB lookup table" in table[0]
    assert lines[lines.index(table[0]) - 1].strip() == "name: qwen3.8-flash-next-oq4e"
    set_model_name(path, "qwen3.8-27b-4bit")
    assert not any(l.strip().startswith("ngram_table:") for l in path.read_text().splitlines())
    path.write_text("listen:\n  port: 1300\n")
    set_model_name(path, "qwen4-35b-a3b-4bit")
    assert path.read_text().startswith("model:\n  name: qwen4-35b-a3b-4bit\n  ngram_table: memory ")
