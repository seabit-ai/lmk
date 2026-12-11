"""A prefix cache that survives a model reload and a reboot (wish list WISH-001).

mlx-engine keeps its cache in an unnamed temporary file with the index in
memory, so every reload starts cold. This module swaps in two pieces with the
engine's own interfaces:

  PersistentBlobStore   — one file per record; "the file exists" IS "the record
                          exists". Write-to-temp + rename, so a crash leaves at
                          worst a stray temp file, never a half record.
  PersistentPromptCacheStore — the engine's store, plus: restore the index from
                          what is on disk at startup; keep the files on close.

The cache directory is keyed by the model's weights and by OUR record format
version — not by the engine commit (design OOBE §E′): an engine upgrade that
leaves the records readable must not cost the user a 100 GB cache. Whether it
does is settled by an integration test at upgrade time; if it fails, bump
CACHE_FORMAT_VERSION.
"""
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable, Optional

from lmk import log

CACHE_FORMAT_VERSION = 2  # 2: records written with dflash before engine 39c17a2 carry wrong RoPE positions after a restore
_LAYOUT_FILE = "layout.json"
_SUFFIX = ".safetensors"


def model_identity(model_path: Path, repo: Optional[str] = None, revision: Optional[str] = None,
                   kv_cache_bits: int = 16, projection_sha256: Optional[str] = None) -> str:
    """Changes whenever the weights or the model config change. A HuggingFace
    snapshot is named by its commit hash; a local directory has no such name,
    so its files are fingerprinted. A quantized KV cache writes records of another
    shape, so it gets its own directory; 16 leaves the identity as it always was."""
    h = hashlib.sha256()
    h.update(f"lmk-cache-v{CACHE_FORMAT_VERSION}|".encode())
    if kv_cache_bits != 16:
        h.update(f"kv{kv_cache_bits}|".encode())
    if projection_sha256:
        # records computed with a control vector projected out are another model's records; the scale and
        # the layers are constants of lmk.projection, so the file alone names the difference
        h.update(f"esp:{projection_sha256}|".encode())
    if revision:
        h.update(f"hf:{repo}@{revision}".encode())
    else:
        for f in sorted(model_path.iterdir()):
            if f.suffix in (".safetensors", ".json") and f.is_file():
                st = f.stat()
                h.update(f"{f.name}:{st.st_size}:{st.st_mtime_ns}|".encode())
    return h.hexdigest()[:24]


_CACHEDIR_TAG = "Signature: 8a477f597d28d172789f06886806bc55\n# This directory holds lmk's prompt cache. It can be deleted; lmk rebuilds it.\n"


def _exclude_from_time_machine(directory: Path) -> None:
    try:
        subprocess.run(["tmutil", "addexclusion", str(directory)], check=False, capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        pass  # not macOS, or tmutil unavailable: the tag file still marks it for other backup tools


MIN_FREE_DISK_BYTES = 10 * 1024**3


def cache_budget(max_bytes: int, used_bytes: int, free_disk_bytes: int) -> int:
    """cache.max_size IS the limit (design OOBE §C2, revised). One guard on top of it:
    the disk keeps MIN_FREE_DISK_BYTES free — below that the cache stops growing and
    gives space back, least recently used first.

    Deliberately NOT the engine's own budget (one full context's worth, at most a quarter
    of the free disk): that sizes a temporary cache for one conversation. Ours is
    persistent and shared by weeks of conversations, and a limit the user wrote down
    must not be silently undercut by a formula."""
    return max(0, min(max_bytes, used_bytes + free_disk_bytes - MIN_FREE_DISK_BYTES))


def prepare_cache_root(cache_root: Path,
                       exclude_from_backup: Callable[[Path], None] = _exclude_from_time_machine) -> None:
    """The cache directory, tagged and kept out of Time Machine. What goes when it is full is
    decided record by record across every model (OtherModelsRecords, trim_to_limit)."""
    cache_root.mkdir(parents=True, exist_ok=True)
    tag = cache_root / "CACHEDIR.TAG"
    if not tag.exists():
        tag.write_text(_CACHEDIR_TAG)
        exclude_from_backup(cache_root)


class OtherModelsRecords:
    """Everything the other models' directories hold, so cache.max_size can be one limit for all of
    them (design 2026-10-20-cache-limit-spans-models). Scanned once: while lmk runs, only the live
    model's store writes here, and this object is the only one that removes from the others."""

    def __init__(self, cache_root: Path, live_identity: str):
        self.bytes = 0
        self._records: list[tuple[int, int, Path]] = []  # (last used, size, file), newest first: pop() takes the oldest
        self._evicted_records = self._evicted_bytes = self._emptied_dirs = 0
        for d in cache_root.iterdir():
            if not d.is_dir() or d.name == live_identity:
                continue
            for f in d.rglob("*"):
                if f.is_file():
                    st = f.stat()
                    self.bytes += st.st_size
                    if f.name.endswith(_SUFFIX):
                        self._records.append((st.st_mtime_ns, st.st_size, f))
        self._records.sort(reverse=True)

    def oldest_used(self) -> Optional[int]:
        return self._records[-1][0] if self._records else None

    def evict_oldest(self) -> int:
        """Removes the least recently used record of any other model; returns its bytes."""
        _, size, path = self._records.pop()
        path.unlink(missing_ok=True)
        self.bytes -= size
        self._evicted_records += 1
        self._evicted_bytes += size
        directory = path.parent
        if not any(f.name.endswith(_SUFFIX) for f in directory.iterdir()):  # a model with no records left: its layout file goes too
            self.bytes -= sum(f.stat().st_size for f in directory.rglob("*") if f.is_file())
            shutil.rmtree(directory, ignore_errors=True)
            self._emptied_dirs += 1
        return size

    def take_evicted(self) -> tuple[int, int, int]:
        """(records, bytes, directories emptied) since the last call; for one log line per trim."""
        taken = (self._evicted_records, self._evicted_bytes, self._emptied_dirs)
        self._evicted_records = self._evicted_bytes = self._emptied_dirs = 0
        return taken


def trim_to_limit(limit: int, live_used: Callable[[], int], live_oldest_used: Callable[[], Optional[int]],
                  live_evict_oldest: Callable[[], None], others: OtherModelsRecords) -> None:
    """While the live model's records and everyone else's hold more than `limit`, the record used
    longest ago goes, whichever model it belongs to. On a tie the other model's goes."""
    while live_used() + others.bytes > limit:
        theirs, mine = others.oldest_used(), live_oldest_used()
        if theirs is not None and (mine is None or theirs <= mine):
            others.evict_oldest()
        elif mine is not None:
            live_evict_oldest()
        else:
            break


# Keys look like "record:<sha256>:<kind>", and kinds contain underscores
# (state_checkpoint), so ":" maps to a character that appears in neither.
_KEY_SEP_IN_FILE = "@"


def _file_name(key: str) -> str:
    return key.replace(":", _KEY_SEP_IN_FILE) + _SUFFIX


def _key_of(file_name: str) -> str:
    return file_name[: -len(_SUFFIX)].replace(_KEY_SEP_IN_FILE, ":")


class PersistentBlobStore:
    """Same surface as the engine's TemporarySafetensorBlobStore. Not
    thread-safe, like the original: access is owned by the cache I/O thread."""

    def __init__(self, directory: Path):
        self._dir = directory
        self._dir.mkdir(parents=True, exist_ok=True)
        for stray in self._dir.glob("*.tmp"):
            stray.unlink(missing_ok=True)

    def keys_oldest_first(self) -> list[str]:
        files = [f for f in self._dir.iterdir() if f.name.endswith(_SUFFIX)]
        files.sort(key=lambda f: f.stat().st_mtime_ns)
        return [_key_of(f.name) for f in files]

    def put(self, key: str, arrays: dict[str, Any], safetensor_metadata: dict[str, str]) -> int:
        import mlx.core as mx

        path = self._dir / _file_name(key)
        if path.exists():
            return path.stat().st_size
        tmp = path.with_suffix(".tmp")
        # mx.save_safetensors appends ".safetensors" to a bare path; hand it a file object
        with open(tmp, "wb") as f:
            mx.save_safetensors(f, arrays, safetensor_metadata)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        return path.stat().st_size

    def load_record(self, key: str) -> list[Any]:
        from mlx_engine.model_kit.batched_vision.prompt_cache.blob_store import _load_record_from_file

        with open(self._dir / _file_name(key), "rb") as f:
            return _load_record_from_file(f)

    def exists(self, key: str) -> bool:
        return (self._dir / _file_name(key)).exists()

    def size(self, key: str) -> int:
        return (self._dir / _file_name(key)).stat().st_size

    def last_used_ns(self, key: str) -> int:
        try:
            return (self._dir / _file_name(key)).stat().st_mtime_ns
        except FileNotFoundError:
            return 0  # a record that vanished is the oldest thing there is

    def touch(self, key: str) -> None:
        try:
            os.utime(self._dir / _file_name(key))
        except FileNotFoundError:
            pass

    def delete(self, key: str) -> None:
        (self._dir / _file_name(key)).unlink(missing_ok=True)

    def close(self) -> None:
        pass  # the whole point: the records stay


def _layout_to_json(layout, engine_commit: str) -> dict:
    return {"written_by_engine_commit": engine_commit,  # for the record only; not part of the identity
            "layer_kinds": list(layout.layer_kinds),
            "layer_indices_by_kind": {k: list(v) for k, v in layout.layer_indices_by_kind.items()},
            "rotating_window_size": layout.rotating_window_size}


def make_persistent_store_class(directory: Path, max_bytes: int, engine_commit: str, created: list):
    """Build the store class the engine will instantiate in place of its own.
    A class (not an instance) because the engine constructs it itself; the
    instance is appended to `created` so lmk can report its size."""
    from mlx_engine.model_kit.batched_vision.prompt_cache.cache_store import VlmPromptCacheStore
    from mlx_engine.model_kit.batched_vision.prompt_cache.types import PromptCacheLayout, PromptCacheRecordMetadata

    class PersistentPromptCacheStore(VlmPromptCacheStore):
        def __init__(self, max_kv_size: Optional[int] = None, enable_disk_cache: bool = True):
            super().__init__(max_kv_size=max_kv_size, enable_disk_cache=False)  # skip the temp-file store
            self._base_dir = directory
            self._blob_store = PersistentBlobStore(directory)
            self._others = OtherModelsRecords(directory.parent, directory.name)
            self._empirical_budget_set = False
            self._max_cache_store_bytes = max_bytes  # _restore_index evicts against the real budget below
            self._restore_index()
            created.append(self)

        def _free_disk_bytes(self) -> int:
            return shutil.disk_usage(directory).free

        def _limit(self) -> int:
            """cache.max_size for the whole directory, lowered while the disk is nearly full."""
            return cache_budget(max_bytes, self._total_bytes + self._others.bytes, self._free_disk_bytes())

        def commit_budget_update(self, max_cache_store_bytes: int) -> None:
            # the engine's estimate is ignored on purpose: see cache_budget
            super().commit_budget_update(self._limit())

        def _evict_if_needed(self) -> None:
            # the limit is shared: this model may take other models' oldest records to make room, and they
            # are taken before this model's own newer ones (design 2026-10-20-cache-limit-spans-models)
            limit = self._max_cache_store_bytes = self._limit()
            trim_to_limit(limit, lambda: self._total_bytes, self._oldest_own_use, self._evict_oldest_own, self._others)
            records, freed, dirs = self._others.take_evicted()
            if records:
                log.info("LmkCacheOtherModelsTrimmed", "dropped the least recently used records of other models to stay within cache.max_size",
                         records=records, mib=round(freed / 1048576, 1), modelsEmptied=dirs,
                         limitMib=round(limit / 1048576, 1), otherModelsMib=round(self._others.bytes / 1048576, 1))

        def _oldest_own_use(self) -> Optional[int]:
            key = next(iter(self._lru_keys), None)
            return None if key is None else self._blob_store.last_used_ns(key)

        def _evict_oldest_own(self) -> None:
            self._evict_key(next(iter(self._lru_keys)))

        def stats(self) -> dict:
            # evictions since start, next to used/max: a cache at its cap trades old records for new
            # ones on every save, and a shrunk chain restores less (research 2026-10-09 PCM-005)
            return {"dir": str(directory), "used_bytes": self._total_bytes, "max_bytes": max_bytes,
                    "other_models_bytes": self._others.bytes,
                    "records": len(self._record_metadata_by_key),
                    "evictions": self._cache_evictions, "evicted_bytes": self._cache_evicted_bytes,
                    "disk_low": self._free_disk_bytes() < MIN_FREE_DISK_BYTES}

        def _restore_index(self) -> None:
            layout_path = directory / _LAYOUT_FILE
            keys = self._blob_store.keys_oldest_first()
            if not layout_path.exists():
                # records without a layout cannot be interpreted: start clean
                for key in keys:
                    self._blob_store.delete(key)
                log.info("LmkCacheRestored", "no prior cache for this model", dir=str(directory), records=0)
                return
            raw = json.loads(layout_path.read_text())
            self._layout = PromptCacheLayout(layer_kinds=raw["layer_kinds"],
                                             layer_indices_by_kind=raw["layer_indices_by_kind"],
                                             rotating_window_size=raw["rotating_window_size"])
            for key in keys:  # oldest first → LRU order is rebuilt as we touch
                _, chunk_key, record_kind = key.split(":", 2)
                self._record_metadata_by_key[key] = PromptCacheRecordMetadata(
                    chunk_key=chunk_key, record_kind=record_kind,
                    layer_indices=list(self._layout.layer_indices_by_kind.get(record_kind, [])))
                super()._touch_cache_entry(key)
            log.info("LmkCacheRestored", "prefix cache restored from disk", dir=str(directory),
                     records=len(keys), mib=round(self._total_bytes / 1048576, 1))
            self._evict_if_needed()

        def commit_pending_save(self, pending_save) -> None:
            had_layout = self._layout is not None
            super().commit_pending_save(pending_save)
            if not had_layout and self._layout is not None:
                tmp = directory / (_LAYOUT_FILE + ".tmp")
                tmp.write_text(json.dumps(_layout_to_json(self._layout, engine_commit)))
                os.replace(tmp, directory / _LAYOUT_FILE)

        def _touch_cache_entry(self, key: str) -> None:
            super()._touch_cache_entry(key)
            self._blob_store.touch(key)  # mtime carries the LRU order across restarts

        def close(self) -> None:
            pass  # keep index and files; the process is going away anyway

    return PersistentPromptCacheStore
