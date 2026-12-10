"""The two config files lmk writes (design OOBE §C, the same scheme as kitten's):

  config.yaml          seeded once as a REAL config — every value written out, nothing
                       commented away (owner, 2026-09-22) — then never touched: it is the user's.
  config.yaml.example  ours: rewritten whenever its content differs, so it is always the current
                       full reference. A REAL config too (owner, 2026-09-24): the defaults plus the
                       default model's recommended settings, every other choice as a commented line.
"""
import os
from pathlib import Path
from typing import Optional

from lmk.config import (DEFAULT_CACHE_MAX_SIZE, lmk_home, DEFAULT_HOST, DEFAULT_MAX_PARALLEL, DEFAULT_MAX_QUEUE,
                        DEFAULT_MAX_WAIT_SECONDS, DEFAULT_PORT)
from lmk.models import DEFAULT_MODEL_NAME, KV16_FROM_MAC_GB, TESTED_MODELS, smallest_mac_gb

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


def _seed_text(model_name: str = DEFAULT_MODEL_NAME) -> str:
    home = _home_for_humans()
    table = ngram_table_line(model_name)
    table = table + "\n" if table else ""
    return f"""\
# lmk configuration — these are the values in use. After a change: `lmk up` (it restarts the service).
# Every setting, with the tested models as lines to uncomment: config.yaml.example next to this file.

model:
  name: {model_name:<24} # a tested model; `lmk up --choose` lists the ones that fit this Mac
{table}  # repo: mlx-community/Qwen3-30B-A3B-4bit   # {_WHAT["repo"]}
  # path: ~/.lmstudio/models/lmstudio-community/Qwen3.8-27B-MLX-4bit   # {_WHAT["path"]}
  # reasoning_effort: low        # {_WHAT["reasoning_effort"]}
  kv_cache_bits: auto            # {_WHAT["kv_cache_bits"]}
  # kv_cache_bits: 16            # 16 on any Mac, or 8: about twice the context, slower on long ones
  # speculative_decoding: true   # {_WHAT["speculative_decoding"]}
  # draft: dflash2               # {_WHAT["draft"]}
  # thinking: false              # {_WHAT["thinking"]}
  # context_length: 65536        # {_WHAT["context_length"]}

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
    """One commented `name:` line per tested model, smallest Mac first: choosing a model = uncommenting
    a line. Nothing else here — sizes, speeds and what each is good for are on the model pages."""
    order = sorted(TESTED_MODELS, key=lambda n: smallest_mac_gb(TESTED_MODELS[n]))
    return "\n".join(f"  # name: {name}" for name in order)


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
# then `lmk up`. The values are the defaults, except the two the {DEFAULT_MODEL_NAME} page recommends.
# What each setting does and what we measured: README.md "Configuration" and docs/models/<name>.md.

model:
  name: {DEFAULT_MODEL_NAME:<24} # a tested model, one of these (each has a page under docs/models/):
{_model_lines()}
  # repo: mlx-community/Qwen3-30B-A3B-4bit   # {_WHAT["repo"]}
  # path: ~/.lmstudio/models/lmstudio-community/Qwen3.8-27B-MLX-4bit   # {_WHAT["path"]}
  # The next two are the {DEFAULT_MODEL_NAME} page's recommendation; for another model its page says which to keep.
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
    """Returns True when the file was created."""
    if path.exists():
        return False
    _write_atomically(path, _seed_text(model_name))
    return True


class CannotEditConfig(Exception):
    pass


_SOURCE_KEYS = ("name:", "repo:", "path:")


def set_model_name(path: Path, name: str) -> None:
    """`lmk up --choose` on a config that exists: the one edit lmk makes to the user's file. The line that
    names the model becomes `name: <name>`, and the `ngram_table:` line under it is the new model's
    (ngram_table_line; none for a model without the table). Every other line, comments included, stays as it is. A file
    this cannot be done to by text (a `model: {...}` on one line) is left alone and CannotEditConfig raised."""
    lines = path.read_text().splitlines()
    start = next((i for i, l in enumerate(lines) if l.rstrip() == "model:"), None)
    if start is None:
        if any(l.startswith("model:") for l in lines):
            raise CannotEditConfig("its model section is written on one line")
        lines = ["model:", f"  name: {name}"] + ([ngram_table_line(name)] if ngram_table_line(name) else []) + [""] + lines
    else:
        end = next((i for i in range(start + 1, len(lines))
                    if lines[i].strip() and not lines[i][0].isspace() and not lines[i].startswith("#")), len(lines))
        named = [i for i in range(start + 1, end) if lines[i].strip().startswith(_SOURCE_KEYS)]
        if named:
            indent = lines[named[0]][: len(lines[named[0]]) - len(lines[named[0]].lstrip())]
            lines[named[0]] = f"{indent}name: {name}"
            for i in reversed(named[1:]):
                del lines[i]
        else:
            lines.insert(start + 1, f"  name: {name}")
        # the model before had its own answer about the table; the new one's goes under its name
        end = next((i for i in range(start + 1, len(lines))
                    if lines[i].strip() and not lines[i][0].isspace() and not lines[i].startswith("#")), len(lines))
        lines[start + 1:end] = [l for l in lines[start + 1:end] if not l.strip().startswith("ngram_table:")]
        at = next(i for i in range(start + 1, len(lines)) if lines[i].strip() == f"name: {name}")
        if ngram_table_line(name):
            lines.insert(at + 1, ngram_table_line(name))
    before = path.read_text()
    _write_atomically(path, "\n".join(lines) + "\n")
    from lmk.config import ModelSource, load_config

    # a ConfigError here is another setting that does not suit the new model: the edit stands, and the caller's
    # own load_config reports it by name
    if load_config(path).model.source != ModelSource("name", name):
        _write_atomically(path, before)
        raise CannotEditConfig("the edit did not give a config that names this model")


def refresh_example(config_path: Path) -> bool:
    """Compares content, not mtime: a no-op start leaves the file untouched."""
    example = config_path.with_name(config_path.name + ".example")
    want = example_text()
    if example.exists() and example.read_text() == want:
        return False
    _write_atomically(example, want)
    return True
