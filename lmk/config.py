"""~/.lmk/config.yaml — every key is optional (design OOBE §C).

The model's settings live in a file of their own, ~/.lmk/model-configs/<name>.yaml, and config.yaml names it
in one line, `model: <name>` (design 2026-12-12-per-model-config). The older shape, a `model:` section in
config.yaml itself, is still read: an upgrade must not stop a running service; `lmk up` moves it over.

Defaults live here, in code. The seeded config.yaml writes every value in use (OOBE C4) —
copied from these defaults once, then the file is the user's; a missing key still means
the default here.
"""
import hashlib
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import yaml

from lmk.memory import get_current_memory
from lmk.models import DEFAULT_MODEL_NAME, TESTED_MODELS, auto_kv_cache_bits, mac_memory_gb, table_on_ssd

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 1235
DEFAULT_CACHE_MAX_SIZE = "200G"
# Why these numbers: docs/design/2026-09-20-memory-guard.md §F.
# What running side by side gains depends on how long the conversations are (research MG-006, MG-008):
# two tiny prompts together reach 1.7x the speed of one; two 27k-token conversations reach 1.0x.
DEFAULT_MAX_PARALLEL = 2
DEFAULT_MAX_QUEUE = 16           # six sessions, each with a turn and a background call, and room to spare
DEFAULT_MAX_WAIT_SECONDS = 600   # behind one 100k-token cold prompt (~5 min) plus one 8k-token answer (~4 min)


def lmk_home() -> Path:
    return Path(os.environ.get("LMK_HOME") or Path.home() / ".lmk")


def config_path() -> Path:
    return lmk_home() / "config.yaml"


MODEL_CONFIGS = "model-configs"


def model_config_path(config: Path, name: str) -> Path:
    """The file `model: <name>` in this config.yaml points at."""
    return config.parent / MODEL_CONFIGS / f"{name}.yaml"


def model_settings_file(config: Path) -> Path:
    """Where the model's settings are: its model file, or config.yaml itself in the older shape."""
    try:
        raw = yaml.safe_load(config.read_text()) or {}
    except (OSError, yaml.YAMLError):
        return config
    name = raw.get("model") if isinstance(raw, dict) else None
    return model_config_path(config, name) if isinstance(name, str) else config


class ConfigError(Exception):
    def __init__(self, message: str, where: Optional[Path] = None):
        super().__init__(message)
        self.where = where   # the file the mistake is in; None: config.yaml


@dataclass(frozen=True)
class ModelSource:
    """Exactly one way of naming the model: a tested name, any HF repo, or a local directory."""
    kind: str  # "name" | "repo" | "path"
    value: str

    @property
    def repo(self) -> Optional[str]:
        if self.kind == "name":
            return TESTED_MODELS[self.value].repo
        return self.value if self.kind == "repo" else None

    @property
    def path(self) -> Optional[Path]:
        return Path(self.value).expanduser() if self.kind == "path" else None


KV_CACHE_BITS = (16, 8, 4)  # what the engine's batched path quantizes to; 16 means no quantization
MODEL_KEYS = {"name", "repo", "path", "context_length", "thinking", "reasoning_effort", "kv_cache_bits",
              "speculative_decoding", "draft", "draft_weights", "draft_tokens", "ngram_table",
              "experimental_speed_projection", "id"}  # id: refused with its own message below
DRAFT_KINDS = ("mtp", "dflash2")


@dataclass(frozen=True)
class ModelConfig:
    id: str  # what clients put in "model": the tested name, or the repo / directory name in lower case
    source: ModelSource
    context_length: Optional[int]  # None: the model's own maximum
    thinking: Optional[bool]       # None: the template's default (Qwen: on). False: the model answers without thinking
    reasoning_effort: Optional[str]  # for templates that know it (Qwen3.8: low / medium / xhigh; Qwen4: low / high / xhigh); None: the template's default
    kv_cache_bits: int = 16        # 16 = the model's own precision; 8 / 4 quantize the KV cache (more context, same memory)
    kv_cache_bits_auto: bool = False  # not set in config.yaml: chosen by this Mac's memory (models.auto_kv_cache_bits)
    speculative_decoding: bool = False  # draft tokens and let the model check them; needs the draft lmk up fetched
    draft: Optional[str] = None         # which drafter: mtp (the model's own head) / dflash2; None: the model page's default
    draft_weights: Optional[str] = None  # repo / path models only: model (None) / official / a repo / a folder; design 2026-10-20-draft-for-any-model
    draft_tokens: Optional[int] = None  # tokens drafted per round; None: the draft model's own setting
    ngram_table: Optional[str] = None   # Qwen4-family models: ssd / memory; None (model.repo / model.path left to choose): on SSD when the whole model does not fit (lmk.ngramtable)
    ngram_table_auto: bool = True       # not set in config.yaml
    experimental_speed_projection: Optional[Path] = None  # a control vector file the user fetched (lmk.projection); None: off

    def template_kwargs(self) -> dict:
        kwargs = {}
        if self.thinking is not None:
            kwargs["enable_thinking"] = self.thinking
        if self.reasoning_effort is not None:
            kwargs["reasoning_effort"] = self.reasoning_effort
        return kwargs


@dataclass(frozen=True)
class RequestsConfig:
    max_parallel: int       # answered at the same time
    max_queue: int          # waiting for their turn; one more is refused at once
    max_wait_seconds: int   # a request that could not start by then is refused


@dataclass(frozen=True)
class LmkConfig:
    model: ModelConfig
    host: str
    port: int
    cache_dir: Path
    cache_max_bytes: int
    log_dir: Path
    requests: RequestsConfig = RequestsConfig(DEFAULT_MAX_PARALLEL, DEFAULT_MAX_QUEUE, DEFAULT_MAX_WAIT_SECONDS)


_SIZE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*([KMGT])?I?B?\s*$", re.IGNORECASE)
_UNIT = {None: 1, "K": 1024, "M": 1024**2, "G": 1024**3, "T": 1024**4}


def parse_size(text) -> int:
    m = _SIZE.match(str(text))
    if not m:
        raise ConfigError(f"cannot read size {text!r} — write it like 200G or 500M")
    return int(float(m.group(1)) * _UNIT[m.group(2).upper() if m.group(2) else None])


def _section(raw: dict, key: str) -> dict:
    value = raw.get(key)
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ConfigError(f"{key} must be a section with keys under it, not {value!r}")
    return value


def _positive_int(section: dict, where: str, key: str, default: int) -> int:
    value = section.get(key)
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ConfigError(f"{where}.{key} must be a whole number, 1 or more (found {value!r})")
    return value


def _model_source(model: dict) -> ModelSource:
    unknown = sorted(set(model) - MODEL_KEYS)
    if unknown:
        raise ConfigError(f"model: unknown setting {', '.join(unknown)} — the settings are {', '.join(sorted(MODEL_KEYS))} "
                          "(a misspelling would otherwise be ignored silently)")
    named = [k for k in ("name", "repo", "path") if model.get(k)]
    if len(named) > 1:
        raise ConfigError(f"model: name, repo and path each say which model to load, so keep only one of them (found {', '.join(named)})")
    if not named:
        return ModelSource("name", DEFAULT_MODEL_NAME)
    kind, value = named[0], str(model[named[0]])
    if kind == "name" and value not in TESTED_MODELS:
        raise ConfigError(f"model.name {value!r} is not in the tested list ({', '.join(TESTED_MODELS)}) — "
                          "for any other HuggingFace model use model.repo")
    return ModelSource(kind, value)


def _default_model_id(source: ModelSource) -> str:
    if source.kind == "name":
        return source.value
    return Path(source.value).name.lower()


def load_config(path: Optional[Path] = None) -> LmkConfig:
    path = path or config_path()
    raw = {}
    if path.exists():
        raw = yaml.safe_load(path.read_text()) or {}
        if not isinstance(raw, dict):
            raise ConfigError(f"{path} must be a YAML mapping")
    model_file = None
    if isinstance(raw.get("model"), str):
        model_file = model_config_path(path, raw["model"])
        model = read_model_file(model_file, raw["model"])
    else:
        model = _section(raw, "model")
    listen, cache, log, requests = (_section(raw, k) for k in ("listen", "cache", "log", "requests"))
    try:
        model_config = _model_config(model)
    except ConfigError as e:
        raise ConfigError(str(e), where=model_file) from None
    return LmkConfig(
        model=model_config,
        host=str(listen.get("host") or DEFAULT_HOST),
        port=int(listen.get("port") or DEFAULT_PORT),
        cache_dir=Path(str(cache.get("dir") or lmk_home() / "cache")).expanduser(),
        cache_max_bytes=parse_size(cache.get("max_size") or DEFAULT_CACHE_MAX_SIZE),
        log_dir=Path(str(log.get("dir") or lmk_home() / "logs")).expanduser(),
        requests=RequestsConfig(
            max_parallel=_positive_int(requests, "requests", "max_parallel", DEFAULT_MAX_PARALLEL),
            max_queue=_positive_int(requests, "requests", "max_queue", DEFAULT_MAX_QUEUE),
            max_wait_seconds=_positive_int(requests, "requests", "max_wait_seconds", DEFAULT_MAX_WAIT_SECONDS)),
    )


def _model_config(model: dict) -> ModelConfig:
    source = _model_source(model)
    context_length = model.get("context_length")
    if context_length is not None:
        context_length = int(context_length)
        if context_length <= 0:
            raise ConfigError("model.context_length must be positive")
    if "id" in model:
        raise ConfigError("model.id is gone (2026-09-22): the name clients use is always the model's name — "
                          f"here that is {_default_model_id(source)!r}. Remove the id: line")
    thinking = model.get("thinking")
    if thinking is not None and not isinstance(thinking, bool):
        raise ConfigError("model.thinking must be true or false")
    effort = model.get("reasoning_effort")
    if effort is False or (isinstance(effort, str) and effort.lower() == "off"):
        # YAML reads a bare `off` as false. Qwen4 calls no-thinking an effort level; its template refuses
        # "off" unless enable_thinking is false too (exp11), so lmk has one way to say it
        raise ConfigError("model.reasoning_effort: off — to answer without thinking write `thinking: false` and remove the reasoning_effort line")
    if effort is not None and (not isinstance(effort, str) or not effort):
        raise ConfigError("model.reasoning_effort must be one of the effort levels on the model's page, such as low / high / xhigh")
    kv_bits = model.get("kv_cache_bits")
    kv_bits_auto = kv_bits is None or kv_bits == "auto"
    if kv_bits_auto:
        kv_bits = auto_kv_cache_bits(mac_memory_gb(get_current_memory().read().total_bytes),
                                     TESTED_MODELS.get(source.value) if source.kind == "name" else None)
    if isinstance(kv_bits, bool) or not isinstance(kv_bits, int) or kv_bits not in KV_CACHE_BITS:
        raise ConfigError(f"model.kv_cache_bits must be auto or one of {', '.join(map(str, KV_CACHE_BITS))} "
                          f"(auto = chosen by this Mac's memory; 16 = the model's own precision; "
                          f"8 halves what each token of context costs in memory) — got {kv_bits!r}")
    speculative = model.get("speculative_decoding", False)
    if not isinstance(speculative, bool):
        raise ConfigError("model.speculative_decoding must be true or false")
    draft = model.get("draft")
    if draft is not None and draft not in DRAFT_KINDS:
        raise ConfigError(f"model.draft must be one of {', '.join(DRAFT_KINDS)} (which drafter speculative decoding uses; "
                          f"leave it out for the model page's default) — got {draft!r}")
    draft_weights = model.get("draft_weights")
    if draft_weights is not None:
        if not isinstance(draft_weights, str) or not draft_weights:
            raise ConfigError("model.draft_weights must be model (the model's own head), official (lmk's copy of the original "
                              f"Qwen3.8-27B head), a HuggingFace repo, or a folder starting with ./ or / or ~ — got {draft_weights!r}")
        if source.kind == "name":
            raise ConfigError("model.draft_weights only applies to model.repo and model.path; a tested model uses the draft its "
                              "page lists (model.draft picks mtp or dflash2)")
    if draft == "dflash2" and source.kind != "name":
        raise ConfigError("model.draft: dflash2 is trained for the tested Qwen3.8-27B and not checked against other models; "
                          "for model.repo / model.path use mtp (model.draft_weights says whose head)")
    draft_tokens = model.get("draft_tokens")
    if draft_tokens is not None and (isinstance(draft_tokens, bool) or not isinstance(draft_tokens, int)
                                     or not 1 <= draft_tokens <= 16):
        raise ConfigError(f"model.draft_tokens must be a whole number from 1 to 16 (tokens drafted per round) — got {draft_tokens!r}")
    ngram_table = model.get("ngram_table")
    if ngram_table == "auto":
        ngram_table = None
    if ngram_table is not None and ngram_table not in ("ssd", "memory"):
        raise ConfigError("model.ngram_table must be auto, ssd or memory (where a Qwen4-family model's n-gram embedding table "
                          f"is kept; auto = in memory when the whole model fits, on SSD when it does not) — got {ngram_table!r}")
    ngram_table_auto = ngram_table is None
    if ngram_table is None and source.kind == "name":
        # a tested model follows the same line as the README's table (models.table_on_ssd): on SSD only where
        # its page lists it that way and the whole model would leave no useful context. The listed Qwen4 is not
        # listed that way — it was accepted on SSD on one 96 GB Mac, where it fits anyway (NGT-004)
        tested = TESTED_MODELS[source.value]
        ngram_table = "ssd" if table_on_ssd(tested, mac_memory_gb(get_current_memory().read().total_bytes)) else "memory"
    projection = model.get("experimental_speed_projection")
    if projection is not None and (not isinstance(projection, str) or not projection.strip()):
        raise ConfigError("model.experimental_speed_projection must be the path of the vector file "
                          f"(docs/experimental-speed-projection.md); remove the line to turn it off — got {projection!r}")
    if projection is not None and speculative:
        # design 2026-12-10-experimental-speed-projection, point 6: never a partial projection. The draft path
        # was not run with a vector loaded (lmk has no draft it can load for the one model the vector fits)
        raise ConfigError("model.experimental_speed_projection and model.speculative_decoding: true were never run together — "
                          "remove one of the two lines")
    return ModelConfig(id=_default_model_id(source), source=source,
                       context_length=context_length, thinking=thinking, reasoning_effort=effort,
                       kv_cache_bits=int(kv_bits), kv_cache_bits_auto=kv_bits_auto, speculative_decoding=speculative, draft=draft, draft_weights=draft_weights, draft_tokens=draft_tokens,
                       ngram_table=ngram_table, ngram_table_auto=ngram_table_auto,
                       experimental_speed_projection=None if projection is None else Path(projection.strip()).expanduser())


_FILE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def read_model_file(path: Path, name) -> dict:
    """The `model:` section of a model file (design per-model-config §3): that section and nothing else."""
    if not isinstance(name, str) or not _FILE_NAME.match(name):
        raise ConfigError(f"model: {name!r} — write the name of a file in {MODEL_CONFIGS}/, without .yaml "
                          "(letters, digits, '.', '-', '_')")
    if not path.exists():
        raise ConfigError(f"model: {name} — there is no {path}. `lmk up` writes it for a tested model; "
                          f"for any other, copy {MODEL_CONFIGS}/model.yaml.example there")
    text = path.read_text()
    raw = yaml.safe_load(text) or {}
    if not isinstance(raw, dict):
        raise ConfigError("a model file is a `model:` section with the settings under it", where=path)
    for key in raw:
        if key != "model":
            line = next((i + 1 for i, l in enumerate(text.splitlines()) if l.startswith(f"{key}:")), None)
            at = f"line {line}: " if line else ""
            raise ConfigError(f"{at}{key}: belongs in config.yaml — a model file holds the model: section only", where=path)
    try:
        return _section(raw, "model")
    except ConfigError as e:
        raise ConfigError(str(e), where=path) from None


def app_dir() -> Path:
    return Path(__file__).resolve().parent.parent


def build_id() -> str:
    """Written by the installer. A running service reports the build it was started
    from, so `lmk up` can tell that the code on disk is newer."""
    try:
        return (app_dir() / "BUILD").read_text().strip() or "dev"
    except OSError:
        return "dev"


def fingerprint(cfg: LmkConfig, revision: Optional[str]) -> str:
    """Everything a running service was started with. `lmk up` compares the running
    one's with what the files on disk say now; different means restart."""
    return hashlib.sha256(f"{build_id()}|{cfg!r}|{revision}".encode()).hexdigest()[:16]
