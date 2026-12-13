"""lmk pull / up / status / logs / down  (design OOBE §A, §E; the first run: design 2026-12-07-first-run).

One machine, one model, always on. `up` returns only when the server answers a real request.
"""
import argparse
import json
import os
import shutil
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

import yaml

from lmk import render, service
from lmk.clock import get_current_clock
from lmk.memory import get_current_memory
from lmk.config import (ConfigError, LmkConfig, app_dir, config_path, fingerprint, load_config, model_config_path,
                        model_settings_file)
from lmk.configfiles import (CannotEditConfig, move_model_section, refresh_example, seed_config, use_model,
                             write_model_file)
from lmk.report import ISSUES_URL
from lmk.models import (TESTED_MODELS, ModelNotDownloaded, download_state, mac_memory_gb, missing_weight_files,
                        model_page_url, models_that_fit, other_bit_widths_that_fit, recommended_model, resolve_model)

READY_TIMEOUT_S = 600  # a cold load of a large model from a slow disk; normally ~10s


def _say(text: str = "") -> None:
    print(text, flush=True)


def _fail(text: str, code: int) -> int:
    print(text, file=sys.stderr, flush=True)
    return code


class _StopWithCode(Exception):
    def __init__(self, code: int):
        super().__init__(code)
        self.code = code


def _config() -> LmkConfig:
    """For the commands that only look. They write nothing: config.yaml not existing yet is how
    `lmk up` knows no model was chosen on this Mac."""
    return load_config()


def _config_for_start(choose: bool = False) -> LmkConfig:
    """For `up` and `pull`. The first time, the model is chosen for this Mac and config.yaml and the model's file
    are written with it; `choose` asks again on a config that exists. An older config.yaml is moved to the
    per-model shape first (design 2026-12-12-per-model-config). Raises _StopWithCode when the question is left."""
    path = config_path()
    where = render.short_path(str(path))
    if not path.exists():
        name = _choose_model(ask=sys.stdin.isatty() and sys.stdout.isatty())
        seed_config(path, name)
        _say(f"  wrote {where} and {render.short_path(str(model_config_path(path, name)))} "
             f"(every value in use is written out; edit them, then `lmk up`)")
    else:
        _write_named_model_file(path)
        load_config()   # a mistake in the file is reported before anything else is changed or asked
        if choose and not (sys.stdin.isatty() and sys.stdout.isatty()):
            _fail(f"✗ `lmk up --choose` asks a question and needs a terminal. Without one: set the model: line in {where}", 2)
            raise _StopWithCode(2)
        try:
            moved = move_model_section(path)
        except CannotEditConfig as e:
            moved = None
            _say(f"  lmk could not move the model settings out of {where} by itself ({e}); it keeps working as it is")
        if moved:
            target, backup = moved
            _say(f"  moved the model settings from {where} to {render.short_path(str(target))} "
                 f"(the original: {render.short_path(str(backup))})")
        if choose:
            if model_settings_file(path) == path:      # still the older shape: the move above did not happen
                _fail(f"✗ the model settings are still a section of {where}; move them to "
                      f"{render.short_path(str(path.parent / 'model-configs'))}/<name>.yaml and write `model: <name>` there", 2)
                raise _StopWithCode(2)
            name = _choose_model(ask=True)
            try:
                wrote = write_model_file(path, name)
                use_model(path, name)
            except CannotEditConfig as e:
                _fail(f"✗ lmk could not change {where} by itself ({e}). Set it there:\n    model: {name}", 2)
                raise _StopWithCode(2) from e
            file = render.short_path(str(model_config_path(path, name)))
            if wrote:
                _say(f"  {where} now says model: {name}; its settings, from the model's page, are in {file}")
            else:
                _say(f"  {where} now says model: {name}; its settings are in {file}, as you left them.\n"
                     f"  What the page recommends: {model_page_url(name)}")
    refresh_example(path)
    return load_config()


def _write_named_model_file(path) -> None:
    """config.yaml names a tested model by hand and its file is not there yet: written from the page, as
    `--choose` would."""
    try:
        name = yaml.safe_load(path.read_text()).get("model")
    except (OSError, AttributeError, yaml.YAMLError):
        return
    if isinstance(name, str) and name in TESTED_MODELS and write_model_file(path, name):
        _say(f"  wrote {render.short_path(str(model_config_path(path, name)))} from the model's page")


def _choose_model(ask: bool) -> str:
    """A tested model that fits this Mac: the user's pick from the list, or without a terminal the
    recommended one (design 2026-12-07-first-run §A, §D)."""
    from lmk import bench

    mac_gb = mac_memory_gb(get_current_memory().read().total_bytes)
    names = models_that_fit(mac_gb)
    if not names:
        smallest = min(TESTED_MODELS, key=lambda n: TESTED_MODELS[n].size_gb)
        _say(f"None of the tested models fits a Mac with {mac_gb} GB. The smallest is {smallest} "
             f"({TESTED_MODELS[smallest].size_gb:.1f} GB);\nany MLX model on HuggingFace can be named instead, as model.repo in "
             f"{render.short_path(str(config_path()))}.")
        return smallest
    label = render.mac_label(bench.machine()["chip"], mac_gb)
    recommended = recommended_model(mac_gb)   # one of names: every recommended model is a row of the list
    if not ask:
        _say(f"  {recommended}: the tested model lmk recommends for {label}. To pick another:  lmk up --choose")
        return recommended
    others = other_bit_widths_that_fit(mac_gb)
    by_name = names + [o for group in others.values() for o in group]
    states = {n: download_state(TESTED_MODELS[n].repo) for n in names}
    _say(render.model_choices(names, mac_gb, label, states, recommended, others))
    default = names.index(recommended) + 1
    while True:
        try:
            answer = input(f"\nWhich one? [{default}, the recommended one] ").strip()
        except (EOFError, KeyboardInterrupt):
            _say("\nnothing chosen, nothing changed.")
            raise _StopWithCode(130) from None
        if not answer:
            return recommended
        if answer.isdigit() and 1 <= int(answer) <= len(names):
            return names[int(answer) - 1]
        if answer in by_name:
            return answer
        _say(f"  a number from 1 to {len(names)}, a model's name, or Enter for {default}")


def _get_status(cfg: LmkConfig, timeout: float = 2.0) -> Optional[dict]:
    try:
        with urllib.request.urlopen(f"{render.base_url(cfg.host, cfg.port)}/lmk/v1/status", timeout=timeout) as r:
            body = json.loads(r.read())
    except (OSError, ValueError):
        return None
    return body if isinstance(body, dict) and "model" in body and "in_flight" in body else None


def _tail(path: Path, lines: int) -> list[str]:
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 65536))
            return f.read().decode(errors="replace").splitlines()[-lines:]
    except OSError:
        return []


# ---- pull ----

def cmd_pull(_args) -> int:
    """Download now, start later. `lmk up` downloads what is missing by itself (owner, 2026-09-24)."""
    try:
        cfg = _config_for_start()
    except _StopWithCode as e:
        return e.code
    source = cfg.model.source
    if source.kind == "path":
        _say(f"model.path points at a directory on this disk ({source.path}) — there is nothing to download.")
        return 0
    try:
        resolve_model(source)
        _say(f"✓ {source.repo} is already downloaded.")
    except ModelNotDownloaded:
        code = _download_model(source, again="lmk pull")
        if code:
            return code
    code = _download_draft(source, cfg.model.draft, cfg.model.draft_weights, again="lmk pull", required=False)
    if code:
        return code
    _say("  next:  lmk up")
    return 0


def _download_model(source, again: str) -> int:
    """The configured model into the shared HuggingFace cache, with one progress line.
    `again` is the command that resumes an interrupted download. Returns an exit code, 0 = done.
    Nothing on this path imports mlx-engine (it breaks huggingface_hub's download)."""
    from lmk import pull

    name = source.value if source.kind == "name" else source.repo
    try:
        total = pull.total_bytes(source.repo)
    except Exception as e:  # network, auth, a repo that does not exist: all end the same way for the user
        return _fail(f"✗ cannot reach {source.repo} on HuggingFace: {e}", 1)
    from lmk.modelfit import why_bytes_do_not_fit

    too_big = why_bytes_do_not_fit(total)   # before the download, not after it (2026-12-07)
    if too_big and source.kind == "name" and TESTED_MODELS[source.value].ngram_table_gb:
        # the n-gram table is downloaded but can stay on SSD (lmk.ngramtable): what must fit is the rest
        too_big = why_bytes_do_not_fit(total - int(TESTED_MODELS[source.value].ngram_table_gb * 1e9))
    if too_big:
        return _fail(f"✗ {too_big}\n  Nothing was downloaded.", 3)
    cache = pull.repo_cache_dir(source.repo).parent
    cache.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(cache).free
    if free < total * 1.05:
        return _fail(f"✗ not enough disk space: {source.repo} is {pull.gb(total)}, "
                     f"{pull.gb(free)} free in {render.short_path(str(cache))}", 1)
    origin = "" if name == source.repo else f" from {source.repo}"
    _say(f"{name} is not on this Mac yet — downloading {pull.gb(total)}{origin} into "
         f"{render.short_path(str(cache))}\n(the shared HuggingFace cache; interrupt any time, `{again}` continues where it stopped)")
    try:
        snapshot = pull.download(source.repo, label=name, total=total, say=_say)
    except KeyboardInterrupt:
        return _fail(f"\nstopped. `{again}` continues from here.", 130)
    except pull.DownloadFailed as e:
        return _fail(f"✗ download failed: {e}\n  `{again}` continues from where it stopped.", 1)
    missing = missing_weight_files(snapshot)
    if missing:
        return _fail(f"✗ the download finished but {len(missing)} weight file(s) are missing — run `{again}` again", 1)
    _say(f"✓ downloaded {source.repo}")
    return 0


def _download_draft(source, kind, weights, again: str, required: bool) -> int:
    """The draft model for speculative decoding — the configured kind (model.draft) or the model
    page's default — when lmk knows one for this model; for a repo model, the repo or `official` that
    model.draft_weights names (its own head and a folder need no download). `required`: the config has
    speculative_decoding on, so without it lmk cannot start."""
    from lmk import pull
    from lmk.models import DraftNotDownloaded, draft_repo_for, resolve_draft

    repo = draft_repo_for(source, kind, weights)
    if repo is None:
        return 0
    try:
        resolve_draft(source, kind, weights)
        return 0
    except DraftNotDownloaded:
        pass
    try:
        total = pull.total_bytes(repo)
        pull.download(repo, label="its draft model (for speculative_decoding: true)", total=total, say=_say)
    except KeyboardInterrupt:
        return _fail(f"\nstopped. `{again}` continues from here.", 130)
    except Exception as e:  # noqa: BLE001 - the model works without its draft, unless the config demands it
        if required:
            return _fail(f"✗ speculative_decoding is on, but its draft model {repo} could not be downloaded: {e}\n"
                         f"  try `{again}` again, or set speculative_decoding: false", 3)
        _say(f"  (could not fetch the draft model {repo}: {e} — the model works without it; `{again}` again later)")
        return 0
    _say(f"✓ downloaded {repo}")
    return 0


# ---- up ----

def _resolve_or_download(cfg: LmkConfig):
    """The model directory; downloads the model (and, when the config needs it, its draft) first
    when they are not on this Mac. Raises _StopWithCode with the exit code of a failed download."""
    try:
        resolved = resolve_model(cfg.model.source)
    except ModelNotDownloaded as e:
        if cfg.model.source.kind == "path":
            raise
        code = _download_model(cfg.model.source, again="lmk up")
        if code:
            raise _StopWithCode(code) from e
        resolved = resolve_model(cfg.model.source)
    if cfg.model.speculative_decoding:
        code = _download_draft(cfg.model.source, cfg.model.draft, cfg.model.draft_weights, again="lmk up", required=True)
        if code:
            raise _StopWithCode(code)
    return resolved


def _why_it_did_not_start(cfg: LmkConfig, since_ms: Optional[int] = None) -> str:
    """The log lines of THIS start. The previous life's LmkReady and its traceback are still in
    the files, and shown next to a fresh failure they point the reader the wrong way."""
    out = []
    events = _since(_tail(cfg.log_dir / "lmk.jsonl", 40), since_ms)[-8:]
    if events:
        out += [f"  last events ({render.short_path(str(cfg.log_dir / 'lmk.jsonl'))}):"] + \
               [f"    {render.log_line(l)}" for l in events]
    # the JSON lines in stderr are the same events again; what only stderr has is a traceback
    stderr = [l for l in _since(_tail(cfg.log_dir / "lmk.stderr.log", 60), since_ms) if _time_ms(l) is None][-15:]
    if stderr:
        out += [f"  last output ({render.short_path(str(cfg.log_dir / 'lmk.stderr.log'))}):"] + [f"    {l}" for l in stderr]
    return "\n".join(out)


def _since(lines: list[str], since_ms: Optional[int]) -> list[str]:
    """Lines from this start on: from the first log line stamped at or after since_ms, or — when
    the process died before writing one (a traceback and nothing else) — after the last older line."""
    if since_ms is None:
        return lines
    first_fresh = last_stale = None
    for i, line in enumerate(lines):
        stamp = _time_ms(line)
        if stamp is None:
            continue
        if stamp >= since_ms:
            first_fresh = i if first_fresh is None else first_fresh
        else:
            last_stale = i
    if first_fresh is not None:
        return lines[first_fresh:]
    return lines[last_stale + 1:] if last_stale is not None else lines


def _time_ms(line: str) -> Optional[int]:
    if not line.startswith("{"):
        return None
    try:
        stamp = json.loads(line).get("time_ms")
    except ValueError:
        return None
    return stamp if isinstance(stamp, int) else None


def _smoke(cfg: LmkConfig) -> Optional[str]:
    body = json.dumps({"model": cfg.model.id, "max_tokens": 8, "stream": False,
                       "messages": [{"role": "user", "content": "Say OK."}]}).encode()
    req = urllib.request.Request(f"{render.base_url(cfg.host, cfg.port)}/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json", "X-Lmk-Purpose": "smoke"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            json.loads(r.read())["choices"][0]
    except (OSError, ValueError, KeyError, IndexError) as e:
        return str(e)
    return None


def _first_bench(url: str, status: dict) -> None:
    """The first start of a model on this Mac goes on to measure it (design 2026-12-07-first-run §C): the one
    moment a new user sees, on their own Mac, that the answer is right and a conversation picks up where it left off.
    Never fails `lmk up`: lmk is up either way."""
    from lmk import bench

    if status.get("in_flight") or status.get("waiting"):
        return
    _say("")
    _say(f"First start of {status['model']['id']} on this Mac — measuring, about a minute — Ctrl-C to skip")
    try:
        result = bench.run_bench(bench.stream_via_http(url), status["model"]["id"])
    except KeyboardInterrupt:
        _say("\n  skipped. lmk is up; measure any time:  lmk bench")
        return
    except Exception as e:  # noqa: BLE001 - a measurement that fails must not look like a start that failed
        _say(f"  the measurement did not finish ({e}). lmk is up; try again:  lmk bench")
        return
    _say(bench.human_block(result))
    if result.canary_ok is False:
        _say(_CANARY_FAILED)
    _say("  measure again, and get these as a row for docs/benchmarks.md:  lmk bench")


_CANARY_FAILED = ("\n  The answer did not match. The numbers above are not to be trusted, and we want to know about this Mac:\n"
                  f"  run  lmk report  and paste it into an issue at {ISSUES_URL}")


def cmd_up(args) -> int:
    clock = get_current_clock()
    if (app_dir() / ".git").exists():
        return _fail("✗ this is a source checkout. The service must not run from a working tree (switching\n"
                     "  branches would take it down) — install it first:  make install", 2)
    try:
        cfg = _config_for_start(choose=args.choose)
    except _StopWithCode as e:
        return e.code
    try:
        resolved = _resolve_or_download(cfg)
    except ModelNotDownloaded as e:
        return _fail(f"✗ {e}", 3)
    except FileNotFoundError as e:
        return _fail(f"✗ {e}", 3)
    except _StopWithCode as e:
        return e.code

    from lmk.modelfit import why_it_does_not_fit

    too_big = why_it_does_not_fit(resolved.path, ngram_table=cfg.model.ngram_table)
    if too_big:
        return _fail(f"✗ {too_big}", 3)

    from lmk import projection

    vector = cfg.model.experimental_speed_projection
    if vector is not None and not vector.is_file():
        return _fail(f"✗ {projection.no_file(vector)}\n  docs/experimental-speed-projection.md says where the file comes from; "
                     f"or remove the line from {render.short_path(str(model_settings_file(config_path())))}", 3)

    url = render.base_url(cfg.host, cfg.port)
    running = _get_status(cfg)
    if running is not None and running.get("config_fingerprint") == fingerprint(cfg, resolved.revision):
        _say(render.status_block(running, url) + "\n\n" + render.connect_block(url, running["model"]))
        return 0
    if running is None:
        owner = service.port_owner(cfg.port)
        if owner and not service.is_registered():
            return _fail(f"✗ port {cfg.port} is taken by {owner}.\n  Stop that, or pick another port under "
                         f"listen: in {render.short_path(str(config_path()))}", 4)

    from lmk.persistcache import model_identity

    # this model's cache directory appears with its first load: none yet = it has never started on this Mac
    now = model_identity(resolved.path, repo=cfg.model.source.repo, revision=resolved.revision,
                         kv_cache_bits=cfg.model.kv_cache_bits,
                         projection_sha256=None if vector is None else projection.file_sha256(vector))
    first_start = not (cfg.cache_dir / now).is_dir()

    if running is not None or service.is_registered():
        _say("Restarting lmk — the code or the configuration changed since it started." if running is not None
             else "lmk is registered but not answering; starting it again.")
        if running is not None and running.get("in_flight"):
            _say(f"  ({len(running['in_flight'])} request(s) in progress will be cut off)")
        was = Path(((running or {}).get("cache") or {}).get("dir") or "").name
        if was and was != now and first_start:
            _say("  The prompt cache starts empty for this model: the first request of each conversation\n"
                 "  reads its whole prompt again (about 3s per 1,000 tokens).")
        if not service.stop(clock.sleep_s):
            return _fail("✗ the running lmk did not stop within two minutes — see `lmk logs`", 5)

    service.start(app_dir(), cfg.log_dir, dict(os.environ))
    started = clock.mono_ms()
    since_ms = clock.wall_ms()  # log lines are stamped with the wall clock
    live = sys.stdout.isatty()  # a counter that rewrites its line is noise in a pipe or a log
    total = _weights_to_load(cfg, resolved.path)
    if not live:
        _say(f"  {render.loading_line(cfg.model.id, None, total)}")
    while True:
        status = _get_status(cfg)
        if status is not None:
            break
        job = service.job_state()
        if job is None or job.exited:
            # a clean exit is `lmk serve` saying a restart will not help; launchd leaves it there
            if job is not None and job.crashed:
                return _fail("✗ lmk crashed while starting.\n" + _why_it_did_not_start(cfg, since_ms), 5)
            return _fail("✗ lmk exited while starting.\n" + _why_it_did_not_start(cfg, since_ms), 5)
        if job.crashed:
            # it was restarted by launchd: the second try will hit the same thing (a load never fails at random)
            return _fail("✗ lmk crashed while starting and launchd started it again.\n" + _why_it_did_not_start(cfg, since_ms), 5)
        if (clock.mono_ms() - started) // 1000 > READY_TIMEOUT_S:
            return _fail(f"✗ lmk did not answer within {READY_TIMEOUT_S}s.\n" + _why_it_did_not_start(cfg, since_ms), 5)
        if live:
            resident = get_current_memory().resident_bytes(job.pid)
            print(f"\r  {render.loading_line(cfg.model.id, resident, total)}" + " " * 12, end="", flush=True)
        clock.sleep_s(1)
    if live:
        print("\r" + " " * 72 + "\r", end="")

    problem = _smoke(cfg)
    if problem:
        return _fail(f"✗ lmk started but a test request failed: {problem}\n" + _why_it_did_not_start(cfg, since_ms), 5)
    status = _get_status(cfg) or status
    _say(render.status_block(status, url))
    if first_start and live:
        _first_bench(url, status)
    # last on the screen: what the user came for
    _say("\n" + render.connect_block(url, status["model"]))
    return 0


# ---- status / logs / down ----

def _status_text(cfg: LmkConfig) -> tuple[str, bool]:
    status = _get_status(cfg)
    if status is not None:
        return render.status_block(status, render.base_url(cfg.host, cfg.port)), True
    if service.is_registered():
        job = service.job_state()
        if job is not None and job.crashed:
            return ("✗ lmk crashes while starting (launchd keeps restarting it).\n"
                    "  see why:  lmk logs --raw      then:  lmk up"), False
        if job is not None and job.loading:
            try:
                total = _weights_to_load(cfg, resolve_model(cfg.model.source).path)
            except (ModelNotDownloaded, FileNotFoundError):
                total = 0
            resident = get_current_memory().resident_bytes(job.pid)
            return (f"… lmk is starting: {render.loading_line(cfg.model.id, resident, total)}\n"
                    "  watch it:  lmk logs -f"), False
        return ("… lmk is registered but not running — it stopped for a reason a restart would not fix.\n"
                "  see why:  lmk logs      then:  lmk up"), False
    return "✗ lmk is not running.\n  start it:  lmk up", False


def _weights_to_load(cfg: LmkConfig, model_path: Path) -> int:
    """The bytes the server reads into memory at start: the model, plus its draft when on."""
    from lmk.modelfit import ngram_table_on_ssd_bytes, weights_bytes
    from lmk.models import resolve_draft

    total = weights_bytes(model_path) - ngram_table_on_ssd_bytes(model_path, cfg.model.ngram_table)
    if cfg.model.speculative_decoding:
        try:
            total += weights_bytes(resolve_draft(cfg.model.source))
        except Exception:  # noqa: BLE001 - the draft's absence is `lmk serve`'s to report, not the progress line's
            pass
    return total


def cmd_status(args) -> int:
    cfg = _config()
    if args.json:
        status = _get_status(cfg)
        _say(json.dumps(status, indent=2, ensure_ascii=False))
        return 0 if status else 1
    if not args.watch:
        text, up = _status_text(cfg)
        _say(text)
        return 0 if up else 1
    clock = get_current_clock()
    try:
        while True:
            text, _ = _status_text(cfg)
            # home + clear-to-end, then the text: no flicker, and a shorter screen leaves nothing behind
            print("\033[H\033[J" + text + "\n\n  refreshing every second — ctrl-c to leave", flush=True)
            clock.sleep_s(1)
    except KeyboardInterrupt:
        return 0


def cmd_logs(args) -> int:
    cfg = _config()
    path = cfg.log_dir / ("lmk.stderr.log" if args.raw else "lmk.jsonl")
    show = (lambda l: l.rstrip("\n")) if args.raw else render.log_line
    if not path.exists():
        return _fail(f"no log yet at {path}", 1)
    for line in _tail(path, args.lines):
        _say(show(line))
    if not args.follow:
        return 0
    clock = get_current_clock()
    with open(path, "r", errors="replace") as f:
        f.seek(0, os.SEEK_END)
        try:
            while True:
                line = f.readline()
                if line:
                    _say(show(line))
                else:
                    clock.sleep_s(0.5)
        except KeyboardInterrupt:
            return 0


def cmd_down(_args) -> int:
    if not service.is_registered() and not service.plist_path().exists():
        _say("lmk is not running, and not set to start at login. Nothing to do.")
        return 0
    if not service.stop(get_current_clock().sleep_s):
        return _fail("✗ lmk did not stop within two minutes — see `lmk logs`", 5)
    service.remove_plist()
    _say("✓ lmk is stopped and will not start at login.\n"
         "  Your model, prompt cache and configuration are kept.  Start again:  lmk up")
    return 0


def cmd_bench(args) -> int:
    import datetime

    from lmk import bench

    if args.url:
        url = args.url.rstrip("/")
        try:
            with urllib.request.urlopen(f"{url}/lmk/v1/status", timeout=2) as r:
                status = json.loads(r.read())
        except (OSError, ValueError):
            return _fail(f"✗ no lmk answers at {url}", 1)
    else:
        cfg = load_config()
        url = render.base_url(cfg.host, cfg.port)
        status = _get_status(cfg)
        if status is None:
            return _fail("✗ lmk is not running.  Start it:  lmk up", 1)
    if status.get("in_flight") or status.get("waiting"):
        return _fail("✗ lmk is busy; a benchmark needs it to itself.  See:  lmk status", 1)
    model = status["model"]
    m = bench.machine()
    _say(f"{model['id']} on {m['chip']} {m['memory_gb']} GB — {render.model_settings(model)} — measuring, about a minute")
    result = bench.run_bench(bench.stream_via_http(url), model["id"], seed=args.seed)
    _say(bench.human_block(result))
    _say("")
    _say(f"  seed {result.seed}   ·   row for docs/benchmarks.md:")
    _say(bench.markdown_row(result, m, status, datetime.date.today().isoformat()))
    if result.canary_ok is False:
        _say(_CANARY_FAILED)
    return 0


def cmd_report(args) -> int:
    """One Markdown block for a GitHub issue: machine, build, config, status, canary, last events and traceback."""
    from lmk import bench, report
    from lmk.config import app_dir, build_id, config_path

    cfg = _config()
    status = _get_status(cfg)
    canary, canary_error = None, None
    if status is not None:
        try:
            canary = bench.run_canary(bench.stream_via_http(render.base_url(cfg.host, cfg.port), timeout_s=300), status["model"]["id"])
        except Exception as e:  # noqa: BLE001 - the report is for exactly the cases where things fail
            canary_error = f"the canary request failed: {e}"
    engine = (status or {}).get("engine") or _engine_commit_on_disk(app_dir())
    try:
        config_text = config_path().read_text()
        model_file = model_settings_file(config_path())
        if model_file != config_path():
            config_text += f"\n# {render.short_path(str(model_file))}\n" + model_file.read_text()
    except OSError as e:
        config_text = f"# could not read: {e}"
    _say(report.markdown(machine=bench.machine(), build=(status or {}).get("build") or build_id(), engine=str(engine)[:7],
                         config_text=config_text, config_path=render.short_path(str(config_path())), status=status,
                         canary=canary, canary_error=canary_error,
                         events=[render.log_line(l) for l in _tail(cfg.log_dir / "lmk.jsonl", args.lines)],
                         stderr=_tail(cfg.log_dir / "lmk.stderr.log", args.lines * 3), url=render.base_url(cfg.host, cfg.port)))
    return 0


def _engine_commit_on_disk(app: Path) -> str:
    try:
        return (app / ".engine" / "mlx-engine" / "COMMIT").read_text().strip()
    except OSError:
        return "?"


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="lmk", description="One local model, always on, for your agent.")
    from lmk.config import build_id

    parser.add_argument("--version", action="version", version=f"lmk {build_id()}",
                        help="the installed build (`lmk status` shows the build that is running)")
    sub = parser.add_subparsers(dest="command", required=True, metavar="command")
    sub.add_parser("pull", help="download the configured model now (lmk up does it too when the model is missing)")
    p = sub.add_parser("up", help="start lmk now and at every login — the first time it offers the tested models that fit "
                                  "this Mac and downloads the one you pick; returns when it answers")
    p.add_argument("--choose", action="store_true", help="pick the model again from the tested ones that fit this Mac")
    p = sub.add_parser("status", help="is it up, what each request is doing, memory, cache, the last few answers")
    p.add_argument("--json", action="store_true", help="the raw status document")
    p.add_argument("-w", "--watch", action="store_true", help="keep the screen up to date (macOS has no `watch`)")
    p = sub.add_parser("logs", help="recent events")
    p.add_argument("-f", "--follow", action="store_true")
    p.add_argument("-n", "--lines", type=int, default=40)
    p.add_argument("--raw", action="store_true", help="the model runtime's own output instead of lmk's events")
    sub.add_parser("down", help="stop lmk and do not start it at login")
    p = sub.add_parser("report", help="one Markdown block for a GitHub issue: this Mac, build, config, status, a canary answer, last events")
    p.add_argument("-n", "--lines", type=int, default=40, help="log lines to include (default 40)")
    p = sub.add_parser("bench", help="measure prefill, cache-hit and decode speed on this Mac; prints a row for docs/benchmarks.md")
    p.add_argument("--url", help="an lmk other than the configured one (default: this Mac's)")
    p.add_argument("--seed", type=int, help="reuse a seed from an earlier run: the cold probe then tests whether "
                                            "the cache still holds that prompt (default: a fresh one, so it is cold)")
    sub.add_parser("serve", help=argparse.SUPPRESS)  # what launchd runs

    args, unknown = parser.parse_known_args(argv)
    if unknown:
        # argparse would report this with the top-level usage, which lists no command's options; the command's
        # own usage shows what it takes (`lmk up --choice` → "usage: lmk up [-h] [--choose]")
        sub.choices[args.command].error(f"unrecognized arguments: {' '.join(unknown)}")
    try:
        if args.command == "serve":
            from lmk.serve import serve

            return serve()
        return {"pull": cmd_pull, "up": cmd_up, "status": cmd_status, "logs": cmd_logs, "down": cmd_down,
                "bench": cmd_bench, "report": cmd_report}[args.command](args)
    except ConfigError as e:
        return _fail(f"✗ {render.short_path(str(e.where or config_path()))}: {e}", 2)
