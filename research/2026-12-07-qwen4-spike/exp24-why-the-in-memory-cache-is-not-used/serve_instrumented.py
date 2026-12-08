"""exp24: `lmk serve` with the engine's hot-cache restore instrumented (stderr, one JSON line per attempt).
Nothing in lmk or the engine is edited; the wrapper is installed before lmk starts."""
import json
import sys

from mlx_engine.model_kit.batched_vision.prompt_cache import coordinator as c

_plan, _load = c.VlmPromptCacheCoordinator._plan_hot_restore, c.VlmPromptCacheCoordinator._load_hot_restore_plan


def plan(self, *, entry, prompt_input_ids, image_spans):
    out = _plan(self, entry=entry, prompt_input_ids=prompt_input_ids, image_spans=image_spans)
    print(json.dumps({"hotPlan": True, "held": None if entry is None else len(entry.prompt_input_ids),
                      "prompt": len(prompt_input_ids), "commonPrefix": None if out is None else out.cached_prefix_len}),
          file=sys.stderr, flush=True)
    return out


def load(self, plan):
    entry = plan.entry
    trim = len(entry.prompt_input_ids) - plan.cached_prefix_len
    refusing = sorted({type(x).__name__ for x in entry.prompt_cache if not x.is_trimmable()})
    classes = sorted({type(x).__name__ for x in entry.prompt_cache})
    out = _load(self, plan)
    print(json.dumps({"hotLoad": True, "held": len(entry.prompt_input_ids), "commonPrefix": plan.cached_prefix_len,
                      "trim": trim, "cacheClasses": classes, "refuseToTrim": refusing, "used": out is not None}),
          file=sys.stderr, flush=True)
    return out


c.VlmPromptCacheCoordinator._plan_hot_restore = plan
c.VlmPromptCacheCoordinator._load_hot_restore_plan = load

from lmk.cli import main  # noqa: E402

sys.argv = ["lmk", "serve"]
sys.exit(main())
