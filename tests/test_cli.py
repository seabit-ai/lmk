"""The decisions `lmk` makes before it touches launchd. The launchd side is verified live."""
import pytest

from lmk import cli, service


class _Memory:
    def __init__(self, resident=0, total_gb=64): self.resident = resident; self.total_gb = total_gb
    def read(self):
        from lmk.memory import MemoryReading
        return MemoryReading("normal", 80, self.total_gb * 1024**3)
    def resident_bytes(self, pid): return self.resident


@pytest.fixture
def mac(monkeypatch):
    """This Mac, as the tests see it: 64 GB unless a test says otherwise (the model lmk picks depends on it)."""
    from lmk import bench, memory

    previous = memory.get_current_memory()
    fake = _Memory()
    memory.set_current_memory(fake)
    monkeypatch.setattr(bench, "machine", lambda: {"chip": "Apple M5", "memory_gb": fake.total_gb})
    yield fake
    memory.set_current_memory(previous)


@pytest.fixture
def home(tmp_path, monkeypatch, mac):
    monkeypatch.setenv("LMK_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: False, raising=False)
    monkeypatch.setattr(service, "is_registered", lambda: False)
    monkeypatch.setattr(service, "port_owner", lambda port: None)
    monkeypatch.setattr(service, "start", lambda *a: pytest.fail("must not start the service"))
    monkeypatch.setattr(cli, "app_dir", lambda: tmp_path / "app")
    monkeypatch.setattr(cli, "_get_status", lambda cfg, timeout=2.0: None)  # never talk to a real lmk on this machine
    return tmp_path / "home"


def test_looking_writes_nothing_so_that_up_still_knows_no_model_was_chosen(home, capsys):
    cli.main(["status"])
    assert not (home / "config.yaml").exists()
    assert "lmk is not running" in capsys.readouterr().out


def _stop_at_the_download(monkeypatch):
    """`up` and `pull` stop where the download would start; what they were about to fetch is returned."""
    from lmk.models import ModelNotDownloaded

    asked = []

    def resolve(source):
        raise ModelNotDownloaded(source.repo, "not downloaded")
    monkeypatch.setattr(cli, "resolve_model", resolve)
    monkeypatch.setattr(cli, "_download_model", lambda source, again: asked.append(source.value) or 1)
    return asked


@pytest.mark.parametrize("total_gb, picked", [(16, "gemma-4-e4b-4bit"), (24, "gemma-4-26b-a4b-4bit"), (32, "qwen3.8-27b-4bit")])
def test_without_a_terminal_the_first_up_takes_the_model_recommended_for_this_macs_memory(home, mac, capsys, monkeypatch,
                                                                                         total_gb, picked):
    from lmk.config import ModelSource, load_config

    mac.total_gb = total_gb
    asked = _stop_at_the_download(monkeypatch)
    assert cli.main(["up"]) == 1
    assert asked == [picked] and load_config().model.source == ModelSource("name", picked)
    out = capsys.readouterr().out
    assert f"{picked}: the tested model lmk recommends for M5 {total_gb} GB" in out and "lmk up --choose" in out
    assert (home / "config.yaml.example").exists()


def _at_a_terminal(monkeypatch, *answers):
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: True, raising=False)
    monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: True)
    monkeypatch.setattr(cli, "download_state", lambda repo: "not downloaded")
    replies = iter(answers)

    def ask(prompt):
        reply = next(replies)
        if isinstance(reply, BaseException):
            raise reply
        return reply
    monkeypatch.setattr("builtins.input", ask)


def test_the_first_up_at_a_terminal_lists_what_fits_and_enter_takes_the_recommended_one(home, mac, capsys, monkeypatch):
    from lmk.config import load_config

    mac.total_gb = 32
    asked = _stop_at_the_download(monkeypatch)
    _at_a_terminal(monkeypatch, "")
    cli.main(["up"])
    out = capsys.readouterr().out
    assert "This Mac has 32 GB. Tested models that fit:" in out and "recommended for M5 32 GB" in out
    assert "qwen3.8-27b-8bit" not in out                       # needs 48 GB
    assert asked == ["qwen3.8-27b-4bit"] and load_config().model.source.value == "qwen3.8-27b-4bit"


def test_a_number_picks_that_row_and_anything_else_is_asked_again(home, mac, capsys, monkeypatch):
    mac.total_gb = 24
    asked = _stop_at_the_download(monkeypatch)
    _at_a_terminal(monkeypatch, "7", "2")
    cli.main(["pull"])                                         # `pull` is a first command too
    assert asked == ["gemma-4-e4b-4bit"]
    assert "a number from 1 to 2, a model's name, or Enter for 1" in capsys.readouterr().out


def test_enter_takes_the_recommended_model_also_when_it_is_not_the_first_row(home, mac, capsys, monkeypatch):
    """Design 2026-12-08-model-list: the list's order is not the recommendation."""
    mac.total_gb = 64
    asked = _stop_at_the_download(monkeypatch)
    _at_a_terminal(monkeypatch, "")
    cli.main(["up"])
    lines = capsys.readouterr().out.splitlines()
    assert lines[2].startswith("   1  qwen4-35b-a3b-4bit") and "recommended" not in lines[2]
    assert lines[3].startswith("   2  qwen3.8-27b-4bit") and lines[3].endswith("recommended for M5 64 GB")
    assert asked == ["qwen3.8-27b-4bit"]


def test_a_bit_width_folded_under_the_list_is_picked_by_its_name(home, mac, capsys, monkeypatch):
    mac.total_gb = 64
    asked = _stop_at_the_download(monkeypatch)
    _at_a_terminal(monkeypatch, "qwen3.8-27b-6bit")
    cli.main(["up"])
    assert "also: qwen3.8-27b-5bit 19G · qwen3.8-27b-6bit 23G · qwen3.8-27b-8bit 30G   (type a name)" in capsys.readouterr().out
    assert asked == ["qwen3.8-27b-6bit"]


def test_leaving_the_question_writes_nothing_so_the_next_up_asks_again(home, mac, capsys, monkeypatch):
    asked = _stop_at_the_download(monkeypatch)
    _at_a_terminal(monkeypatch, KeyboardInterrupt())
    assert cli.main(["up"]) == 130
    assert asked == [] and not (home / "config.yaml").exists()


def test_up_does_not_ask_again_once_a_config_exists_and_choose_does(home, mac, capsys, monkeypatch):
    from lmk.config import load_config

    asked = _stop_at_the_download(monkeypatch)
    cli.main(["up"])                                           # no terminal: the recommended model, a config written
    _at_a_terminal(monkeypatch, "gemma-4-e4b-4bit")
    capsys.readouterr()
    cli.main(["up"])
    assert "Which" not in capsys.readouterr().out and asked == ["qwen3.8-27b-4bit"] * 2
    cli.main(["up", "--choose"])
    out = capsys.readouterr().out
    assert "Tested models that fit" in out and "now says model: gemma-4-e4b-4bit" in out
    assert "from the model's page, are in" in out and (home / "model-configs" / "gemma-4-e4b-4bit.yaml").exists()
    assert asked[-1] == "gemma-4-e4b-4bit" and load_config().model.source.value == "gemma-4-e4b-4bit"
    _at_a_terminal(monkeypatch, "qwen3.8-27b-4bit")
    cli.main(["up", "--choose"])                               # back: its file as it was left, the page named
    out = capsys.readouterr().out
    assert "as you left them" in out and "docs/models/qwen3.8-27b-4bit.md" in out
    assert load_config().model.reasoning_effort == "low"


def test_up_moves_an_older_config_once_and_says_where_the_settings_went(home, capsys, monkeypatch):
    from lmk.config import load_config

    home.mkdir(parents=True)
    (home / "config.yaml").write_text("model:\n  name: gemma-4-e4b-4bit\n  thinking: true\nlisten:\n  port: 9\n")
    before = load_config()
    _stop_at_the_download(monkeypatch)
    cli.main(["up"])
    out = capsys.readouterr().out
    assert "moved the model settings from" in out and "model-configs/gemma-4-e4b-4bit.yaml" in out and "config.yaml.bak-" in out
    assert load_config() == before and (home / "config.yaml").read_text().startswith("model: gemma-4-e4b-4bit ")
    cli.main(["up"])
    assert "moved" not in capsys.readouterr().out


def test_up_writes_the_file_of_a_tested_model_named_by_hand(home, capsys, monkeypatch):
    from lmk.config import load_config

    home.mkdir(parents=True)
    (home / "config.yaml").write_text("model: qwen4-35b-a3b-4bit\n")
    _stop_at_the_download(monkeypatch)
    cli.main(["up"])
    assert "model-configs/qwen4-35b-a3b-4bit.yaml from the model's page" in capsys.readouterr().out
    assert load_config().model.thinking is False


def test_choose_without_a_terminal_says_what_to_edit_instead(home, capsys):
    home.mkdir(parents=True)
    (home / "config.yaml").write_text("listen: {port: 9}\n")
    assert cli.main(["up", "--choose"]) == 2
    assert "needs a terminal" in capsys.readouterr().err
    assert (home / "config.yaml").read_text() == "listen: {port: 9}\n"


def test_a_mac_too_small_for_every_tested_model_is_told_so_and_pointed_at_model_repo(home, mac, capsys, monkeypatch):
    mac.total_gb = 8
    asked = _stop_at_the_download(monkeypatch)
    cli.main(["up"])
    out = capsys.readouterr().out
    assert "None of the tested models fits a Mac with 8 GB" in out and "model.repo" in out
    assert asked == ["gemma-4-e4b-4bit"]                       # the smallest; the download step refuses it with the numbers


def test_a_model_too_big_for_this_mac_is_refused_before_the_download_not_after(home, capsys, monkeypatch):
    """2026-12-07: the check ran on the downloaded files, so a 16 GB Mac fetched 16 GB to be told no."""
    from lmk import modelfit, pull
    from lmk.config import ModelSource

    GB = 1024**3
    monkeypatch.setattr(pull, "total_bytes", lambda repo: int(16.1 * GB))
    monkeypatch.setattr(modelfit, "gpu_working_set_bytes", lambda: (int(12.9 * GB), 16 * GB))
    monkeypatch.setattr(pull, "download", lambda *a, **k: pytest.fail("must not download"))
    monkeypatch.setattr(modelfit.why_bytes_do_not_fit, "__defaults__", (modelfit.gpu_working_set_bytes,))
    assert cli._download_model(ModelSource("name", "qwen3.8-27b-4bit"), again="lmk up") == 3
    err = capsys.readouterr().err
    assert "does not fit this Mac" in err and "Nothing was downloaded." in err and "lmk up --choose" in err


def test_up_downloads_a_missing_model_first_and_stops_with_the_download_error_if_it_fails(home, capsys, monkeypatch):
    """Owner, 2026-09-24: the pull is not a step the user should have to know about, as long as
    the wait shows as a percentage. `lmk pull` stays for downloading now and starting later."""
    from lmk.models import ModelNotDownloaded

    calls = []

    def resolve(source):
        calls.append("resolve")
        if calls.count("resolve") == 1:
            raise ModelNotDownloaded(source.repo, "not downloaded")
        raise FileNotFoundError("stop here: the rest of up needs a real model")

    monkeypatch.setattr(cli, "resolve_model", resolve)
    monkeypatch.setattr(cli, "_download_model", lambda source, again: calls.append(("download", source.repo, again)) or 0)
    assert cli.main(["up"]) == 3
    assert calls == ["resolve", ("download", "lmstudio-community/Qwen3.8-27B-MLX-4bit", "lmk up"), "resolve"]
    assert "stop here" in capsys.readouterr().err
    calls.clear()
    monkeypatch.setattr(cli, "_download_model", lambda source, again: calls.append("download") or 1)   # the download failed
    assert cli.main(["up"]) == 1
    assert calls == ["resolve", "download"]                     # not resolved again, nothing started


def test_up_with_a_model_path_that_is_missing_does_not_try_to_download(home, tmp_path, capsys):
    home.mkdir(parents=True)
    (home / "config.yaml").write_text(f"model: {{path: {tmp_path / 'nowhere'}}}\n")
    assert cli.main(["up"]) == 3
    assert "nowhere" in capsys.readouterr().err


def test_up_names_whoever_holds_the_port_and_stops(home, tmp_path, capsys, monkeypatch):
    (home).mkdir(parents=True)
    (home / "config.yaml").write_text(f"model: {{path: {tmp_path}}}\nlisten: {{port: 1}}\n")
    monkeypatch.setattr(service, "port_owner", lambda port: "Python (pid 528)")
    assert cli.main(["up"]) == 4
    assert "port 1 is taken by Python (pid 528)" in capsys.readouterr().err


def test_up_refuses_to_run_the_service_from_a_source_checkout(home, tmp_path, capsys):
    (tmp_path / "app" / ".git").mkdir(parents=True)
    assert cli.main(["up"]) == 2
    assert "make install" in capsys.readouterr().err


def test_a_config_mistake_is_reported_with_the_file_it_is_in(home, capsys):
    home.mkdir(parents=True)
    (home / "config.yaml").write_text("model: mine\n")
    (home / "model-configs").mkdir()
    (home / "model-configs" / "mine.yaml").write_text("model:\n  name: gemma-4-e4b-4bit\n  thinking: maybe\n")
    assert cli.main(["status"]) == 2
    err = capsys.readouterr().err
    assert "model-configs/mine.yaml: model.thinking must be true or false" in err


def test_pull_has_nothing_to_do_for_a_local_directory(home, tmp_path, capsys):
    home.mkdir(parents=True)
    (home / "config.yaml").write_text(f"model: {{path: {tmp_path}}}\n")
    assert cli.main(["pull"]) == 0
    assert "nothing to download" in capsys.readouterr().out


def test_down_with_nothing_installed_says_so(home, capsys, monkeypatch):
    monkeypatch.setattr(service, "plist_path", lambda: home / "none.plist")
    assert cli.main(["down"]) == 0
    assert "Nothing to do" in capsys.readouterr().out


# ---- the wait in `lmk up`: what it shows while the model loads, and how fast it gives up ----

class _Clock:
    def __init__(self): self.now = 0; self.slept = 0
    def wall_ms(self): return self.now
    def mono_ms(self): return self.now
    def sleep_s(self, s): self.now += int(s * 1000); self.slept += s


@pytest.fixture
def starting(home, tmp_path, monkeypatch):
    """A model on disk, nothing listening, and a service that `lmk up` will start and then watch."""
    from lmk import clock, memory, modelfit, render

    home.mkdir(parents=True)
    (home / "config.yaml").write_text(f"model: {{path: {tmp_path}}}\n")
    monkeypatch.setattr(modelfit, "why_it_does_not_fit", lambda path, **_: None)
    monkeypatch.setattr(modelfit, "weights_bytes", lambda path: 16 * 1024**3)
    monkeypatch.setattr(service, "start", lambda *a: None)
    monkeypatch.setattr(cli, "_smoke", lambda cfg: None)
    monkeypatch.setattr(render, "status_block", lambda status, url: "STATUS")
    monkeypatch.setattr(render, "connect_block", lambda url, model: "CONNECT")
    monkeypatch.setattr(cli, "_first_bench", lambda url, status: print("BENCH"))
    fake = _Clock()
    previous = (clock.get_current_clock(), memory.get_current_memory())
    clock.set_current_clock(fake)
    memory.set_current_memory(_Memory(int(8.2 * 1024**3)))
    yield fake
    clock.set_current_clock(previous[0])
    memory.set_current_memory(previous[1])


def _answers_after(polls: int):
    seen = {"n": 0}

    def status(cfg, timeout=2.0):
        seen["n"] += 1
        return {"model": {"id": "m"}, "in_flight": []} if seen["n"] > polls else None
    return status


def test_up_shows_how_much_of_the_model_is_in_memory_never_the_seconds(starting, capsys, monkeypatch):
    monkeypatch.setattr(cli, "_get_status", _answers_after(3))
    monkeypatch.setattr(service, "job_state", lambda: service.JobState(pid=7, runs=1, last_exit_code=None))
    monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: True)
    assert cli.main(["up"]) == 0
    out = capsys.readouterr().out
    assert "8.2 of 16.0 GB" in out
    assert "s\r" not in out and " 1s" not in out and " 2s" not in out


def _up_at_a_terminal(monkeypatch):
    monkeypatch.setattr(cli, "_get_status", _answers_after(1))
    monkeypatch.setattr(service, "job_state", lambda: service.JobState(pid=7, runs=1, last_exit_code=None))
    monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: True)
    return cli.main(["up"])


def test_the_first_start_of_a_model_measures_it_and_the_paste_block_stays_last(starting, capsys, monkeypatch):
    """Design 2026-12-07-first-run §C: status, then the measurement, then what the user came for."""
    assert _up_at_a_terminal(monkeypatch) == 0
    out = capsys.readouterr().out
    assert out.index("STATUS") < out.index("BENCH") < out.index("CONNECT") and out.rstrip().endswith("CONNECT")


def test_a_model_that_has_started_here_before_is_not_measured_again(starting, tmp_path, capsys, monkeypatch):
    from lmk.config import load_config
    from lmk.persistcache import model_identity

    (load_config().cache_dir / model_identity(tmp_path)).mkdir(parents=True)    # what its first load leaves behind
    assert _up_at_a_terminal(monkeypatch) == 0
    assert "BENCH" not in capsys.readouterr().out


def test_without_a_terminal_the_first_start_is_not_measured(starting, capsys, monkeypatch):
    monkeypatch.setattr(cli, "_get_status", _answers_after(1))
    monkeypatch.setattr(service, "job_state", lambda: service.JobState(pid=7, runs=1, last_exit_code=None))
    assert cli.main(["up"]) == 0
    assert "BENCH" not in capsys.readouterr().out


def test_ctrl_c_skips_the_measurement_and_lmk_stays_up(capsys, monkeypatch):
    from lmk import bench

    def interrupted(stream, model_id, seed=None):
        raise KeyboardInterrupt
    monkeypatch.setattr(bench, "run_bench", interrupted)
    cli._first_bench("http://x", {"model": {"id": "m"}, "in_flight": [], "waiting": []})
    out = capsys.readouterr().out
    assert "First start of m on this Mac — measuring, about a minute — Ctrl-C to skip" in out
    assert "skipped. lmk is up" in out and "lmk bench" in out


def test_a_measurement_that_fails_does_not_look_like_a_start_that_failed(capsys, monkeypatch):
    from lmk import bench

    def broken(stream, model_id, seed=None):
        raise OSError("connection reset")
    monkeypatch.setattr(bench, "run_bench", broken)
    cli._first_bench("http://x", {"model": {"id": "m"}, "in_flight": [], "waiting": []})
    assert "did not finish (connection reset). lmk is up" in capsys.readouterr().out


def test_a_busy_lmk_is_not_measured(capsys, monkeypatch):
    from lmk import bench

    monkeypatch.setattr(bench, "run_bench", lambda *a, **k: pytest.fail("must not measure"))
    cli._first_bench("http://x", {"model": {"id": "m"}, "in_flight": [{"id": 1}], "waiting": []})
    assert capsys.readouterr().out == ""


def test_up_reports_a_crash_loop_at_once_instead_of_waiting_ten_minutes(starting, capsys, monkeypatch):
    monkeypatch.setattr(cli, "_get_status", _answers_after(10**6))
    monkeypatch.setattr(service, "job_state", lambda: service.JobState(pid=None, runs=2, last_exit_code=1))
    assert cli.main(["up"]) == 5
    assert "crashed while starting" in capsys.readouterr().err
    assert starting.slept <= 2


def test_up_reports_a_clean_exit_at_once(starting, capsys, monkeypatch):
    monkeypatch.setattr(cli, "_get_status", _answers_after(10**6))
    monkeypatch.setattr(service, "job_state", lambda: service.JobState(pid=None, runs=1, last_exit_code=0))
    assert cli.main(["up"]) == 5
    assert "exited while starting" in capsys.readouterr().err
    assert starting.slept <= 2


def test_status_while_loading_shows_the_bytes_in_memory(starting, capsys, monkeypatch):
    monkeypatch.setattr(service, "is_registered", lambda: True)
    monkeypatch.setattr(service, "job_state", lambda: service.JobState(pid=7, runs=1, last_exit_code=None))
    assert cli.main(["status"]) == 1
    assert "8.2 of 16.0 GB" in capsys.readouterr().out


def test_status_names_a_crash_loop(starting, capsys, monkeypatch):
    monkeypatch.setattr(service, "is_registered", lambda: True)
    monkeypatch.setattr(service, "job_state", lambda: service.JobState(pid=None, runs=5, last_exit_code=1))
    assert cli.main(["status"]) == 1
    out = capsys.readouterr().out
    assert "crashes while starting" in out and "lmk logs" in out


def test_why_it_did_not_start_shows_only_this_start_not_the_previous_life(home, tmp_path):
    from lmk.config import load_config

    home.mkdir(parents=True, exist_ok=True)
    (home / "config.yaml").write_text(f"model: {{path: {tmp_path}}}\n")
    cfg = load_config()
    cfg.log_dir.mkdir(parents=True, exist_ok=True)
    old = '{"time_ms": 1000, "level": "INFO", "event": "LmkReady", "msg": "serving"}'
    stopping = '{"time_ms": 2000, "level": "INFO", "event": "LmkStopping", "msg": "shutting down"}'
    fresh = '{"time_ms": 5000, "level": "ERROR", "event": "LmkRuntimeMissing", "msg": "not installed"}'
    (cfg.log_dir / "lmk.jsonl").write_text(old + "\n" + stopping + "\n" + fresh + "\n")
    # stderr: the previous life's traceback sits between the old lines and this start's line
    (cfg.log_dir / "lmk.stderr.log").write_text(old + "\nTraceback (old)\n  old frame\n" + fresh + "\n")
    text = cli._why_it_did_not_start(cfg, since_ms=3000)
    assert "LmkRuntimeMissing" in text and "LmkReady" not in text and "Traceback (old)" not in text


def test_why_it_did_not_start_keeps_a_traceback_that_came_before_any_log_line(home, tmp_path):
    from lmk.config import load_config

    home.mkdir(parents=True, exist_ok=True)
    (home / "config.yaml").write_text(f"model: {{path: {tmp_path}}}\n")
    cfg = load_config()
    cfg.log_dir.mkdir(parents=True, exist_ok=True)
    stopping = '{"time_ms": 2000, "level": "INFO", "event": "LmkStopping", "msg": "shutting down"}'
    (cfg.log_dir / "lmk.jsonl").write_text(stopping + "\n")
    (cfg.log_dir / "lmk.stderr.log").write_text(stopping + "\nTraceback (most recent call last):\n  ModuleNotFoundError: x\n")
    text = cli._why_it_did_not_start(cfg, since_ms=3000)
    assert "ModuleNotFoundError: x" in text and "LmkStopping" not in text


def test_version_prints_the_installed_build(capsys):
    from lmk.config import build_id

    with pytest.raises(SystemExit) as e:
        cli.main(["--version"])
    assert e.value.code == 0 and capsys.readouterr().out.strip() == f"lmk {build_id()}"


def test_a_mistyped_option_is_answered_with_the_commands_own_options(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["up", "--choice"])
    err = capsys.readouterr().err
    assert e.value.code == 2 and "usage: lmk up [-h] [--choose]" in err and "unrecognized arguments: --choice" in err


def test_up_says_at_once_that_the_projection_file_is_not_there(starting, home, tmp_path, capsys, monkeypatch):
    (home / "config.yaml").write_text(f"model: {{path: {tmp_path}, experimental_speed_projection: {tmp_path}/nothing.gguf}}\n")
    monkeypatch.setattr(service, "start", lambda *a: pytest.fail("must not start"))
    assert cli.main(["up"]) == 3
    said = capsys.readouterr()
    assert f"✗ model.experimental_speed_projection: no file at {tmp_path}/nothing.gguf" in said.out + said.err


def test_choose_on_an_older_config_that_cannot_be_moved_stops_and_changes_nothing(home, capsys, monkeypatch):
    home.mkdir(parents=True)
    old = "model:\n  name: gemma-4-e4b-4bit\nlisten:\n  port: 9\n"
    (home / "config.yaml").write_text(old)
    (home / "model-configs").mkdir()
    (home / "model-configs" / "gemma-4-e4b-4bit.yaml").write_text("model:\n  name: gemma-4-e4b-4bit\n")
    _at_a_terminal(monkeypatch, "qwen3.8-27b-4bit")
    assert cli.main(["up", "--choose"]) == 2
    out, err = capsys.readouterr()
    assert "could not move the model settings" in out and "still a section of" in err
    assert (home / "config.yaml").read_text() == old
