"""`lmk serve` must exit 0 (not crash-loop under launchd) when a restart cannot fix the problem."""
import json

import pytest

from lmk import engine, serve
from lmk.models import ResolvedModel


def test_a_missing_model_runtime_ends_in_a_clean_exit_that_says_to_reinstall(tmp_path, monkeypatch, capsys):
    from lmk import modelfit

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("LMK_HOME", str(home))
    (home / "config.yaml").write_text(f"model: {{path: {tmp_path}}}\n")
    monkeypatch.setattr(serve, "resolve_model", lambda source: ResolvedModel(path=tmp_path, revision=None))
    monkeypatch.setattr(modelfit, "why_it_does_not_fit", lambda path, **_: None)
    monkeypatch.setattr(engine, "runtime_import_error", lambda: "No module named 'mlx_engine'")
    assert serve.serve() == serve.EXIT_WILL_NOT_FIX_ITSELF
    events = [json.loads(l) for l in capsys.readouterr().err.splitlines() if l.startswith("{")]
    missing = [e for e in events if e["event"] == "LmkRuntimeMissing"]
    assert missing and "mlx_engine" in missing[0]["msg"] and "install" in missing[0]["msg"]


# design 2026-10-20-draft-for-any-model: a draft the config asks for but cannot get ends in a clean exit that says why
def _repo_model_with_speculative(tmp_path, monkeypatch, extra=""):
    from lmk import modelfit

    home = tmp_path / "home"
    home.mkdir()
    model = tmp_path / "model"
    model.mkdir()
    (model / "config.json").write_text(json.dumps({"text_config": {"hidden_size": 64, "vocab_size": 100}}))
    monkeypatch.setenv("LMK_HOME", str(home))
    (home / "config.yaml").write_text(f"model: {{repo: org/Some-Model, speculative_decoding: true{extra}}}\n")
    monkeypatch.setattr(serve, "resolve_model", lambda source: ResolvedModel(path=model, revision="r1"))
    monkeypatch.setattr(modelfit, "why_it_does_not_fit", lambda path, **_: None)
    return model


def _events(capsys):
    return [json.loads(l) for l in capsys.readouterr().err.splitlines() if l.startswith("{")]


def test_a_model_without_its_own_head_ends_in_a_clean_exit_that_names_the_ways_out(tmp_path, monkeypatch, capsys):
    _repo_model_with_speculative(tmp_path, monkeypatch)
    assert serve.serve() == serve.EXIT_WILL_NOT_FIX_ITSELF
    unusable = [e for e in _events(capsys) if e["event"] == "LmkDraftUnusable"]
    assert unusable and "no MTP head" in unusable[0]["msg"] and "`official`" in unusable[0]["msg"]


def test_a_draft_made_for_another_model_ends_in_a_clean_exit_with_both_numbers(tmp_path, monkeypatch, capsys):
    _repo_model_with_speculative(tmp_path, monkeypatch, extra=f", draft_weights: {tmp_path}/draft")
    draft = tmp_path / "draft"
    draft.mkdir()
    (draft / "config.json").write_text(json.dumps({"model_type": "qwen3_5_mtp", "text_config": {"hidden_size": 5120, "vocab_size": 100}}))
    assert serve.serve() == serve.EXIT_WILL_NOT_FIX_ITSELF
    unusable = [e for e in _events(capsys) if e["event"] == "LmkDraftUnusable"]
    assert unusable and "5120" in unusable[0]["msg"] and "64" in unusable[0]["msg"]


def test_a_draft_folder_that_is_not_there_is_named(tmp_path, monkeypatch, capsys):
    _repo_model_with_speculative(tmp_path, monkeypatch, extra=f", draft_weights: {tmp_path}/nope")
    assert serve.serve() == serve.EXIT_WILL_NOT_FIX_ITSELF
    unusable = [e for e in _events(capsys) if e["event"] == "LmkDraftUnusable"]
    assert unusable and "nope" in unusable[0]["msg"]


# design 2026-12-10-experimental-speed-projection, point 6
def _with_projection(tmp_path, monkeypatch, vector_line):
    from lmk import modelfit

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("LMK_HOME", str(home))
    (home / "config.yaml").write_text(f"model: {{path: {tmp_path}, experimental_speed_projection: {vector_line}}}\n")
    monkeypatch.setattr(serve, "resolve_model", lambda source: ResolvedModel(path=tmp_path, revision=None))
    monkeypatch.setattr(modelfit, "why_it_does_not_fit", lambda path, **_: None)
    monkeypatch.setattr(engine, "runtime_import_error", lambda: None)


def _invalid(capsys):
    events = [json.loads(l) for l in capsys.readouterr().err.splitlines() if l.startswith("{")]
    return [e["msg"] for e in events if e["event"] == "LmkConfigInvalid"]


def test_a_projection_file_that_is_not_there_ends_in_a_clean_exit_before_the_model_loads(tmp_path, monkeypatch, capsys):
    _with_projection(tmp_path, monkeypatch, tmp_path / "nothing.gguf")
    monkeypatch.setattr(engine, "MlxEngine", lambda *a, **k: pytest.fail("the model must not load"))
    assert serve.serve() == serve.EXIT_WILL_NOT_FIX_ITSELF
    assert _invalid(capsys) == [f"model.experimental_speed_projection: no file at {tmp_path / 'nothing.gguf'}"]


def test_a_projection_the_model_cannot_take_ends_in_a_clean_exit_with_the_engine_s_reason(tmp_path, monkeypatch, capsys):
    from lmk.projection import ProjectionProblem

    vector = tmp_path / "v.gguf"
    vector.write_bytes(b"x")
    _with_projection(tmp_path, monkeypatch, vector)
    said = "model.experimental_speed_projection: this vector has 47 directions of 2,560 values; m does not have that shape"

    def refuse(*a, **k):
        assert k["projection_path"] == vector
        raise ProjectionProblem(said)

    monkeypatch.setattr(engine, "MlxEngine", refuse)
    assert serve.serve() == serve.EXIT_WILL_NOT_FIX_ITSELF
    assert _invalid(capsys) == [said]
