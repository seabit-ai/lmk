import re
from pathlib import Path

import pytest
import yaml

from lmk.config import ConfigError, ModelSource, RequestsConfig, load_config
from lmk.configfiles import (CannotEditConfig, _home_for_humans, example_text, model_example_text, model_file_text,
                             move_model_section, refresh_example, seed_config, use_model, write_model_file)
from lmk.models import RECOMMENDED_LINES, TESTED_MODELS

DOCS = Path(__file__).resolve().parent.parent / "docs" / "models"


@pytest.fixture
def mac():
    from lmk.memory import MemoryReading, get_current_memory, set_current_memory

    class Fixed:
        def __init__(self, gb): self.gb = gb
        def read(self): return MemoryReading("normal", 80, self.gb * 1024**3)

    before = get_current_memory()
    yield lambda gb: set_current_memory(Fixed(gb))
    set_current_memory(before)


def test_the_default_home_is_written_as_tilde_for_humans(monkeypatch):
    monkeypatch.delenv("LMK_HOME", raising=False)
    assert _home_for_humans() == "~/.lmk"
    monkeypatch.setenv("LMK_HOME", "/tmp/elsewhere")
    assert _home_for_humans() == "/tmp/elsewhere"


def test_seed_names_the_model_in_one_line_and_writes_its_file_from_the_page(tmp_path, monkeypatch):
    monkeypatch.setenv("LMK_HOME", str(tmp_path))
    path = tmp_path / "config.yaml"
    assert seed_config(path) is True
    doc = yaml.safe_load(path.read_text())
    assert set(doc) == {"model", "listen", "cache", "requests", "log"}          # nothing commented away
    assert doc["model"] == "qwen3.8-27b-4bit" and doc["listen"] == {"host": "127.0.0.1", "port": 1235}
    assert doc["cache"] == {"dir": f"{tmp_path}/cache", "max_size": "200G"} and doc["log"] == {"dir": f"{tmp_path}/logs"}
    assert doc["requests"] == {"max_parallel": 2, "max_queue": 16, "max_wait_seconds": 600}
    model_file = tmp_path / "model-configs" / "qwen3.8-27b-4bit.yaml"
    assert model_file.read_text() == model_file_text("qwen3.8-27b-4bit")
    model = load_config(path).model
    assert (model.source, model.reasoning_effort, model.speculative_decoding) == (ModelSource("name", "qwen3.8-27b-4bit"), "low", True)
    assert model.kv_cache_bits_auto        # chosen by the Mac's memory, not pinned for every new user
    path.write_text("listen: {port: 9}\n")
    assert seed_config(path) is False
    assert path.read_text() == "listen: {port: 9}\n"


def test_a_model_file_that_is_there_already_is_never_replaced(tmp_path):
    path = tmp_path / "config.yaml"
    mine = tmp_path / "model-configs" / "gemma-4-e4b-4bit.yaml"
    mine.parent.mkdir()
    mine.write_text("model:\n  name: gemma-4-e4b-4bit\n  thinking: true\n")
    seed_config(path, "gemma-4-e4b-4bit")
    assert write_model_file(path, "gemma-4-e4b-4bit") is False
    assert mine.read_text() == "model:\n  name: gemma-4-e4b-4bit\n  thinking: true\n"
    assert load_config(path).model.thinking is True


def test_each_model_file_is_its_pages_recommended_configuration():
    """The page's block pastes as a model file unchanged (design per-model-config §3), and the file lmk writes is
    that block: RECOMMENDED_LINES is held to every page here."""
    for name in TESTED_MODELS:
        page = (DOCS / f"{name}.md").read_text()
        block = re.search(r"## Recommended configuration\n\n```yaml\n(.*?)```", page, re.S).group(1)
        assert block == "\n".join(["model:", f"  name: {name}", *RECOMMENDED_LINES[name]]) + "\n", name
    assert set(RECOMMENDED_LINES) == set(TESTED_MODELS)


def test_the_examples_load_as_they_are_main_config_and_model_file(tmp_path, monkeypatch):
    """Both examples run (a misspelt key would fail here, not on the user's Mac). The model example's values are the
    defaults, except the two the 27B page recommends (owner, 2026-09-24: "default + 27B")."""
    monkeypatch.setenv("LMK_HOME", str(tmp_path))
    example = tmp_path / "config.yaml.example"
    example.write_text(example_text())
    (tmp_path / "model-configs").mkdir()
    (tmp_path / "model-configs" / "qwen3.8-27b-4bit.yaml").write_text(model_example_text())
    cfg = load_config(example)
    assert cfg.model.source == ModelSource("name", "qwen3.8-27b-4bit")
    assert (cfg.model.reasoning_effort, cfg.model.kv_cache_bits_auto, cfg.model.speculative_decoding) == ("low", True, True)
    assert (cfg.model.thinking, cfg.model.context_length, cfg.model.draft_tokens) == (None, None, None)
    assert (cfg.host, cfg.port) == ("127.0.0.1", 1235)
    assert (cfg.cache_dir, cfg.cache_max_bytes, cfg.log_dir) == (tmp_path / "cache", 200 * 1024**3, tmp_path / "logs")
    assert cfg.requests == RequestsConfig(2, 16, 600)


def test_the_main_example_lists_the_listed_models_and_the_model_example_every_way_of_naming_one():
    text = example_text()
    for name, m in TESTED_MODELS.items():
        assert (f"# model: {name}\n" in text) == m.listed, name    # the line alone: sizes and speeds live on the model page
    assert "qwen3.8-flash-next-oq4e" not in text
    model = model_example_text()
    for needle in ("# kv_cache_bits: 16 ", "# kv_cache_bits: 8 ", "# repo: ", "# path: ~/.lmstudio/models/", "# thinking: false",
                   "# reasoning_effort: ", "# ngram_table: ssd "):
        assert needle in model, needle
    for needle in ("# port: ", "# max_parallel: "):
        assert needle in text, needle
    assert "listen:" not in model


def test_the_examples_are_rewritten_only_when_their_content_differs(tmp_path):
    cfg = tmp_path / "config.yaml"
    example, model_example = tmp_path / "config.yaml.example", tmp_path / "model-configs" / "model.yaml.example"
    assert refresh_example(cfg) is True
    assert refresh_example(cfg) is False
    model_example.write_text("# from an older lmk\n")
    assert refresh_example(cfg) is True
    assert (example.read_text(), model_example.read_text()) == (example_text(), model_example_text())


def test_choosing_again_changes_the_one_model_line_and_nothing_else(tmp_path, monkeypatch):
    monkeypatch.setenv("LMK_HOME", str(tmp_path))
    path = tmp_path / "config.yaml"
    seed_config(path)
    before = path.read_text().splitlines()
    write_model_file(path, "gemma-4-e4b-4bit")
    use_model(path, "gemma-4-e4b-4bit")
    after = path.read_text().splitlines()
    changed = [(a, b) for a, b in zip(before, after) if a != b]
    assert len(before) == len(after) and len(changed) == 1 and changed[0][1].startswith("model: gemma-4-e4b-4bit ")
    cfg = load_config(path).model
    assert (cfg.source, cfg.reasoning_effort, cfg.speculative_decoding) == (ModelSource("name", "gemma-4-e4b-4bit"), None, False)
    use_model(path, "qwen3.8-27b-4bit")             # back again: the 27B's file as it was left
    assert load_config(path).model.reasoning_effort == "low"


def test_a_model_file_holds_the_model_section_only(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("model: mine\n")
    with pytest.raises(ConfigError) as e:
        load_config(path)
    assert "there is no" in str(e.value) and e.value.where is None
    (tmp_path / "model-configs").mkdir()
    mine = tmp_path / "model-configs" / "mine.yaml"
    mine.write_text("model:\n  repo: org/some-model\nlisten:\n  port: 9\n")
    with pytest.raises(ConfigError) as e:
        load_config(path)
    assert "line 3: listen: belongs in config.yaml" in str(e.value) and e.value.where == mine
    mine.write_text("model:\n  repo: org/some-model\n  thinking: maybe\n")
    with pytest.raises(ConfigError) as e:
        load_config(path)
    assert "model.thinking must be true or false" in str(e.value) and e.value.where == mine
    mine.write_text("model:\n  repo: org/some-model\n")
    assert load_config(path).model.id == "some-model"           # the id comes from inside, not from the file's name
    path.write_text("model: ../elsewhere\n")
    with pytest.raises(ConfigError, match="without .yaml"):
        load_config(path)


OLD = """\
# mine
model:
  name: qwen4-35b-a3b-4bit      # tried it
  # name: qwen3.8-27b-4bit
  thinking: false

# the port the agents use
listen:
  port: 1300
"""


def test_an_older_config_moves_its_model_section_out_with_its_comments_and_keeps_a_backup(tmp_path, monkeypatch, mac):
    mac(96)
    monkeypatch.setenv("LMK_HOME", str(tmp_path))
    path = tmp_path / "config.yaml"
    path.write_text(OLD)
    before = load_config(path)
    target, backup = move_model_section(path)
    assert target == tmp_path / "model-configs" / "qwen4-35b-a3b-4bit.yaml"
    assert backup.read_text() == OLD and backup.name.startswith("config.yaml.bak-")
    assert target.read_text().endswith("model:\n  name: qwen4-35b-a3b-4bit      # tried it\n  # name: qwen3.8-27b-4bit\n  thinking: false\n")
    assert path.read_text().startswith("# mine\nmodel: qwen4-35b-a3b-4bit ")
    assert path.read_text().endswith("\n\n# the port the agents use\nlisten:\n  port: 1300\n")
    assert load_config(path) == before
    assert move_model_section(path) is None                     # once


def test_moving_handles_a_one_line_section_and_no_section(tmp_path, monkeypatch):
    monkeypatch.setenv("LMK_HOME", str(tmp_path))
    path = tmp_path / "config.yaml"
    path.write_text(f"model: {{path: {tmp_path}/Some-Model, thinking: false}}\nlisten: {{port: 9}}\n")
    before = load_config(path)
    target, _ = move_model_section(path)
    assert target.name == "some-model.yaml" and load_config(path) == before

    other = tmp_path / "b" / "config.yaml"
    other.parent.mkdir()
    other.write_text("# only a port\nlisten:\n  port: 9\n")
    before = load_config(other)
    target, _ = move_model_section(other)
    assert target.name == "qwen3.8-27b-4bit.yaml" and load_config(other) == before
    assert other.read_text().startswith("# only a port\nmodel: qwen3.8-27b-4bit ")


def test_moving_onto_a_model_file_that_is_there_already_leaves_every_file_as_it_was(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text(OLD)
    mine = tmp_path / "model-configs" / "qwen4-35b-a3b-4bit.yaml"
    mine.parent.mkdir()
    mine.write_text("model:\n  name: qwen4-35b-a3b-4bit\n")
    with pytest.raises(CannotEditConfig):
        move_model_section(path)
    assert path.read_text() == OLD and mine.read_text() == "model:\n  name: qwen4-35b-a3b-4bit\n"
    assert not list(tmp_path.glob("config.yaml.bak-*"))


def test_a_model_with_an_ngram_table_gets_where_the_table_goes_and_why_in_its_file(tmp_path, mac):
    """Owner, 2026-12-10: the choice is written into the config with its reason, not left to a default
    nobody sees."""
    mac(32)
    path = tmp_path / "a" / "config.yaml"
    seed_config(path, "qwen4-35b-a3b-4bit")
    text = (tmp_path / "a" / "model-configs" / "qwen4-35b-a3b-4bit.yaml").read_text()
    line = next(l for l in text.splitlines() if l.strip().startswith("ngram_table:"))
    assert line.startswith("  ngram_table: ssd ") and "12 GB lookup table is read from SSD" in line
    assert "whole model (32 GB) would leave no room for a conversation on this 32 GB Mac" in line
    model = load_config(path).model
    assert (model.ngram_table, model.ngram_table_auto, model.thinking) == ("ssd", False, False)

    mac(96)
    path = tmp_path / "b" / "config.yaml"
    seed_config(path, "qwen4-35b-a3b-4bit")
    text = (tmp_path / "b" / "model-configs" / "qwen4-35b-a3b-4bit.yaml").read_text()
    line = next(l for l in text.splitlines() if l.strip().startswith("ngram_table:"))
    assert line.startswith("  ngram_table: memory ") and "the whole model (32 GB) is loaded on this 96 GB Mac" in line
    assert "ngram_table" not in model_file_text("qwen3.8-27b-4bit")       # no such table: no line
