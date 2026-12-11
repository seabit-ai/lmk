"""`model.experimental_speed_projection` (design 2026-12-10-experimental-speed-projection): a control vector
the user fetched from the strata project, projected out of the model's streams. One config key, a path."""
import hashlib
from pathlib import Path

KEY = "model.experimental_speed_projection"

# The flags strata's installer writes (its docs/DETAILS.md: `--control-vector-scaled <file>:1.0
# --control-vector-layer-range 4 44 --cvec-mode project --cvec-dir per-layer`) and the one combination
# measured on lmk (research 2026-12-10-refusal-direction, exp06 / exp07). Fixed by the design, point 4.
SCALE = 1.0
FIRST_LAYER = 4
LAST_LAYER = 44


class ProjectionProblem(Exception):
    """The configured vector cannot be used; the message is the whole line for the user."""


def no_file(path: Path) -> str:
    return f"{KEY}: no file at {path}"


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def describe(info: dict) -> str:
    """The `lmk status` text for what is loaded."""
    return f"{info['file']} · scale {info['scale']:.1f} · layers {info['first_layer']}–{info['last_layer']}"
