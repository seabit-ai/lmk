"""The config files lmk writes (design OOBE §C, the same scheme as kitten's; design 2026-12-12-per-model-config):

  config.yaml                  seeded once as a REAL config — every value written out, nothing commented away
                               (owner, 2026-09-22) — then the user's. lmk edits it in two places only: the
                               `model:` line (`lmk up --choose`) and, once, moving an older `model:` section out.
  model-configs/<name>.yaml    one per model: written from the model page when the model is first chosen, then
                               the user's.
  config.yaml.example,         ours: rewritten whenever their content differs, so they are always the current
  model-configs/model.yaml.example   full reference. REAL configs too (owner, 2026-09-24).
"""
import os
import time
from pathlib import Path
from typing import Optional

import yaml

from lmk.clock import get_current_clock
from lmk.config import (DEFAULT_CACHE_MAX_SIZE, MODEL_CONFIGS, lmk_home, DEFAULT_HOST, DEFAULT_MAX_PARALLEL, DEFAULT_MAX_QUEUE,
                        DEFAULT_MAX_WAIT_SECONDS, DEFAULT_PORT, model_config_path)
from lmk.models import (DEFAULT_MODEL_NAME, KV16_FROM_MAC_GB, RECOMMENDED_LINES, TESTED_MODELS, model_page_url,
                        smallest_mac_gb)

# One line per setting, shared by the seed and the example so the two never say different things.
# What each setting does and what we measured lives in README "Configuration" and the model pages, not here.
_WHAT = {
    "repo": "instead of name: any MLX model on HuggingFace (address after huggingface.co/); untested by us",
    "path": "instead of name: an MLX model folder already on this Mac — here, one LM Studio downloaded",
    "reasoning_effort": "Qwen3.8: low / medium / xhigh (other models: their page); server-wide",
    "kv_cache_bits": (f"by this Mac's memory: 16 from {KV16_FROM_MAC_GB} GB up (faster on long contexts), "
                      "8 below where the model page tested it (about twice the context); `lmk status` shows which"),
    "speculative_decoding": "a draft guesses tokens, the model checks them (`lmk up` fetches the draft)",
    "draft": "which drafter: mtp (the model's own head, 0.8 GB) or dflash2 (z-lab's, 1.1 GB, guesses more per round); default: the model page's",
    "draft_weights": ("model.repo / model.path only: whose MTP head drafts. model (default) = the head in the model's own files, "
                      "refused if it has none; official = lmk's copy of the original Qwen3.8-27B head; or another draft's "
                      "HuggingFace repo, or a folder starting with ./ or / or ~"),
    "thinking": "false = answer without thinking — not for agents on Qwen3.8 (it invents facts instead of using tools; see its model page); default: the template's own (on for Qwen, off for Gemma)",
    "context_length": "the longest prompt lmk accepts, in tokens. Default: the model's maximum, lowered if memory is short; `lmk status` shows the value in use. A smaller value does not save memory",
    "draft_tokens": "advanced: tokens the draft guesses per round (default: the draft's own)",
    "ngram_table": ("Qwen4 / Flash-Next only: their n-gram embedding table is a third of the weights and is read a few rows "
                    "per token. auto = in memory when the whole model fits this Mac, on SSD when only the rest does; "
                    "`lmk status` shows which"),
    "cache_dir": "processed prompts kept on disk: a conversation continues in about a second, also after a reboot",
    "max_size": "all models' caches together; when full, what was used longest ago is dropped first",
    "max_parallel": "answered at the same time (README: what it gains, measured)",
    "max_queue": "waiting for their turn; one more is refused at once",
    "max_wait_seconds": "a request that could not start by then is refused, and told why",
}


def ngram_table_line(model_name: str, mac_gb: Optional[int] = None) -> Optional[str]:
    """The `ngram_table:` line lmk writes when this model is chosen on this Mac: the choice and its reason, in
    the file where the user can see and change it (owner, 2026-12-10: not a default nobody sees). None for a
    model with no such table."""
    from lmk.memory import get_current_memory
    from lmk.models import TESTED_MODELS, mac_memory_gb, table_on_ssd

    m = TESTED_MODELS.get(model_name)
    if m is None or not m.ngram_table_gb:
        return None
    mac_gb = mac_gb or mac_memory_gb(get_current_memory().read().total_bytes)
    whole, table = round(m.size_gb), round(m.ngram_table_gb)
    if table_on_ssd(m, mac_gb):
        return (f"  ngram_table: ssd               # this model's {table} GB lookup table is read from SSD: loading the whole model "
                f"({whole} GB) would leave no room for a conversation on this {mac_gb} GB Mac. `memory` loads all of it; lmk does not start if that does not fit")
    return (f"  ngram_table: memory            # the whole model ({whole} GB) is loaded on this {mac_gb} GB Mac. `ssd` reads its "
            f"{table} GB lookup table from SSD instead: {table} GB less held, new text reads slower the first time")


def _model_line(name: str) -> str:
    return f"model: {name:<24} # its settings: {MODEL_CONFIGS}/{name}.yaml. `lmk up --choose` lists the tested models that fit this Mac"


def model_file_text(name: str) -> str:
    """The model file lmk writes for a tested model: the model page's recommended configuration, plus where the
    n-gram table goes on this Mac (ngram_table_line)."""
    table = ngram_table_line(name)
    lines = [f"# {name}: its page's recommended configuration — {model_page_url(name)}",
             "# Every model setting, with what it does: model.yaml.example next to this file. After a change: `lmk up`.",
             "", "model:", f"  name: {name}"]
    lines += ([table] if table else []) + list(RECOMMENDED_LINES.get(name, ()))
    return "\n".join(lines) + "\n"


def _seed_text(model_name: str = DEFAULT_MODEL_NAME) -> str:
    home = _home_for_humans()
    return f"""\
# lmk configuration — these are the values in use. After a change: `lmk up` (it restarts the service).
# Every setting: config.yaml.example next to this file.

{_model_line(model_name)}

listen:
  host: {DEFAULT_HOST}
  port: {DEFAULT_PORT}

cache:
  dir: {home}/cache              # {_WHAT["cache_dir"]}
  max_size: {DEFAULT_CACHE_MAX_SIZE}                 # {_WHAT["max_size"]}

requests:
  max_parallel: {DEFAULT_MAX_PARALLEL}                # {_WHAT["max_parallel"]}
  max_queue: {DEFAULT_MAX_QUEUE}                  # {_WHAT["max_queue"]}
  max_wait_seconds: {DEFAULT_MAX_WAIT_SECONDS}          # {_WHAT["max_wait_seconds"]}

log:
  dir: {home}/logs
"""


def _model_lines() -> str:
    """One commented line per listed tested model, smallest Mac first: choosing a model = changing the
    `model:` line. Nothing else here — sizes, speeds and what each is good for are on the model pages."""
    order = sorted((n for n, m in TESTED_MODELS.items() if m.listed), key=lambda n: smallest_mac_gb(TESTED_MODELS[n]))
    return "\n".join(f"# model: {name}" for name in order)


def _draft_family() -> str:
    """The tested models that have a draft head, as one phrase: `the qwen3.8-27b ones`."""
    names = [n for n, m in TESTED_MODELS.items() if m.drafts]
    prefix = os.path.commonprefix(names).rstrip("-")
    return f"the {prefix} ones" if len(names) > 1 and prefix else ", ".join(names)


def example_text() -> str:
    home = _home_for_humans()
    return f"""\
# config.yaml.example — every setting, as a config that runs. lmk rewrites this file at each `lmk up` so it always
# matches the installed version: do not edit it; copy it, or the lines you want, into config.yaml next to it,
# then `lmk up`. The values are the defaults. What each setting does and what we measured: README.md "Configuration".

{_model_line(DEFAULT_MODEL_NAME)}
# One of the tested models (each has a page under docs/models/). `lmk up` writes {MODEL_CONFIGS}/<name>.yaml from
# the page when the file is not there yet; for any other model write the file yourself ({MODEL_CONFIGS}/model.yaml.example).
{_model_lines()}

listen:
  host: {DEFAULT_HOST}
  port: {DEFAULT_PORT}
  # port: 8080

cache:
  dir: {home}/cache              # {_WHAT["cache_dir"]}
  max_size: {DEFAULT_CACHE_MAX_SIZE}                 # {_WHAT["max_size"]}
  # max_size: 50G

requests:
  max_parallel: {DEFAULT_MAX_PARALLEL}                # {_WHAT["max_parallel"]}
  # max_parallel: 1              # one at a time, each at full speed
  max_queue: {DEFAULT_MAX_QUEUE}                  # {_WHAT["max_queue"]}
  max_wait_seconds: {DEFAULT_MAX_WAIT_SECONDS}          # {_WHAT["max_wait_seconds"]}

log:
  dir: {home}/logs
"""


def model_example_text() -> str:
    return f"""\
# model.yaml.example — every model setting, as a model file that runs. lmk rewrites this file at each `lmk up`: do
# not edit it; copy it to <name>.yaml next to it and put `model: <name>` in config.yaml. The values are the defaults,
# except the two the {DEFAULT_MODEL_NAME} page recommends; for another model its page says which to keep.

model:
  name: {DEFAULT_MODEL_NAME:<24} # a tested model; the list is in config.yaml.example, each has a page under docs/models/
  # repo: mlx-community/Qwen3-30B-A3B-4bit   # {_WHAT["repo"]}
  # path: ~/.lmstudio/models/lmstudio-community/Qwen3.8-27B-MLX-4bit   # {_WHAT["path"]}
  reasoning_effort: low          # {_WHAT["reasoning_effort"]}
  # reasoning_effort: xhigh      # the template's own default; scored worse than low on every test
  speculative_decoding: true     # {_WHAT["speculative_decoding"]}
  # speculative_decoding: false  # for a model without a draft: today all but {_draft_family()}
  kv_cache_bits: auto            # {_WHAT["kv_cache_bits"]}
  # kv_cache_bits: 16            # 16 on any Mac
  # kv_cache_bits: 8             # 8 on any Mac; on a model whose page does not list it, untested by us
  # draft: dflash2               # {_WHAT["draft"]}
  # draft_weights: official      # {_WHAT["draft_weights"]}
  # thinking: false              # {_WHAT["thinking"]}
  # context_length: 65536        # {_WHAT["context_length"]}
  # draft_tokens: 3              # {_WHAT["draft_tokens"]}
  # ngram_table: auto            # {_WHAT["ngram_table"]}
  # ngram_table: ssd             # on SSD on any Mac: less memory held, the first read of new text is slower (the model's page has the numbers)
  # ngram_table: memory          # in memory on any Mac; lmk refuses to start if the model then does not fit
"""


def _write_atomically(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def _home_for_humans() -> str:
    """`~/.lmk` when it is the default home, else the real path (a test or trial install)."""
    home = lmk_home()
    return "~/.lmk" if home == Path.home() / ".lmk" else str(home)


def seed_config(path: Path, model_name: str = DEFAULT_MODEL_NAME) -> bool:
    """config.yaml naming this model, and the model's file when it is not there yet. True when config.yaml was created."""
    if path.exists():
        return False
    write_model_file(path, model_name)
    _write_atomically(path, _seed_text(model_name))
    return True


def write_model_file(config: Path, name: str) -> bool:
    """A tested model's file from its page, unless one is there already: the user's settings are never replaced.
    True when written."""
    target = model_config_path(config, name)
    if target.exists():
        return False
    _write_atomically(target, model_file_text(name))
    return True


class CannotEditConfig(Exception):
    pass


def _model_value_line(lines: list[str]) -> Optional[int]:
    return next((i for i, l in enumerate(lines) if l.startswith("model:")), None)


def use_model(path: Path, name: str) -> None:
    """`lmk up --choose`: config.yaml's `model:` line names this model (design per-model-config §1). The config must
    already be in the new shape (move_model_section). Every other line, comments included, stays as it is."""
    lines = path.read_text().splitlines()
    at = _model_value_line(lines)
    if at is None:
        raise CannotEditConfig("it has no model: line")
    lines[at] = _model_line(name)
    _write_atomically(path, "\n".join(lines) + "\n")


def _section_end(lines: list[str], start: int) -> int:
    """The line after a block section that starts at `start`: the next line at column 0 that is not a comment.
    Blank lines and column-0 comments just before it stay with what follows."""
    end = next((i for i in range(start + 1, len(lines))
                if lines[i].strip() and not lines[i][0].isspace() and not lines[i].startswith("#")), len(lines))
    while end > start + 1 and (not lines[end - 1].strip() or lines[end - 1].startswith("#")):
        end -= 1
    return end


def _backup_path(path: Path) -> Path:
    day = time.strftime("%Y-%m-%d", time.localtime(get_current_clock().wall_ms() / 1000))
    candidate, n = path.with_name(f"{path.name}.bak-{day}"), 2
    while candidate.exists():
        candidate, n = path.with_name(f"{path.name}.bak-{day}-{n}"), n + 1
    return candidate


def move_model_section(path: Path) -> Optional[tuple[Path, Path]]:
    """An older config.yaml, with the model's settings in a `model:` section, becomes the new shape: the section's
    text, comments included, goes to model-configs/<name>.yaml and one `model: <name>` line takes its place; the
    original stays as config.yaml.bak-<date> (design per-model-config §4). Returns (model file, backup), None
    when there was nothing to move. Raises CannotEditConfig and leaves every file as it was when it cannot."""
    from lmk.config import _default_model_id, _model_source, load_config, model_config_path

    text = path.read_text()
    raw = yaml.safe_load(text) or {}
    if not isinstance(raw, dict) or isinstance(raw.get("model"), str):
        return None
    model = raw.get("model") or {}
    if not isinstance(model, dict):
        return None              # load_config says what is wrong with it
    before = load_config(path)
    name = _default_model_id(_model_source(model))
    target = model_config_path(path, name)
    if target.exists():
        raise CannotEditConfig(f"{target} is there already; move config.yaml's model: section into it by hand")
    lines = text.splitlines()
    start = _model_value_line(lines)
    if start is None:                        # no section: the default model with its defaults, as before
        body = [f"  name: {name}"]
        first = next((i for i, l in enumerate(lines) if l.strip() and not l.startswith("#")), len(lines))
        lines[first:first] = [_model_line(name), ""]
    elif lines[start].rstrip() == "model:":
        end = _section_end(lines, start)
        body = lines[start + 1:end]
        lines[start:end] = [_model_line(name)]
    else:                                    # `model: {...}` on one line
        body = ["  " + l for l in yaml.safe_dump(model, sort_keys=False).splitlines()]
        lines[start] = _model_line(name)
    backup = _backup_path(path)
    header = [f"# Moved here from config.yaml by `lmk up` (the original: {backup.name}).",
              "# Every model setting, with what it does: model.yaml.example next to this file. After a change: `lmk up`.", ""]
    _write_atomically(backup, text)
    _write_atomically(target, "\n".join(header + ["model:"] + body) + "\n")
    _write_atomically(path, "\n".join(lines) + "\n")
    if load_config(path) != before:
        target.unlink()
        _write_atomically(path, text)
        backup.unlink()
        raise CannotEditConfig("moving the model: section by text did not give the same settings")
    return target, backup


def refresh_example(config_path: Path) -> bool:
    """Both examples (design per-model-config §5). Compares content, not mtime: a no-op start leaves them untouched.
    True when either was written."""
    from lmk.config import MODEL_CONFIGS

    wrote = False
    for example, want in ((config_path.with_name(config_path.name + ".example"), example_text()),
                          (config_path.parent / MODEL_CONFIGS / "model.yaml.example", model_example_text())):
        if example.exists() and example.read_text() == want:
            continue
        _write_atomically(example, want)
        wrote = True
    return wrote
