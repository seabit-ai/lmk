"""What the person at the terminal reads. Pure functions: status JSON in, text out.

Written for someone who runs an agent and has never read lmk's source: say what
is happening and what to type next, in words that need no glossary.
"""
import json
from pathlib import Path
from typing import Optional

from lmk.models import TESTED_MODELS, model_page_url
from lmk.sampling import describe as describe_sampling

FIRST_REQUEST_NOTE = (
    "The first request of a new conversation reads its whole prompt (about 3s per 1,000 tokens).\n"
    "  After that every step starts in about a second — also after a reboot.")


def loading_line(model_id: str, resident_bytes: Optional[int], total_bytes: int) -> str:
    """Progress by bytes in memory against the model's weight bytes — never by seconds, which say
    nothing about how far along a load is. Resident overshoots the weights by the runtime's own
    ~0.4 GB, so it is capped at the total."""
    if not total_bytes or resident_bytes is None:
        return f"loading {model_id} …"
    value, unit = human_bytes(total_bytes).split()  # both numbers in the total's unit: "8.2 of 16.0 GB"
    scale = total_bytes / float(value) if float(value) else 1
    loaded = min(resident_bytes, total_bytes) / scale
    return f"loading {model_id} … {loaded:.{len(value.partition('.')[2])}f} of {value} {unit}"


def human_bytes(n: int) -> str:
    value = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024:
            return f"{value:.0f} {unit}" if unit in ("B", "KB") else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def human_duration(ms: int) -> str:
    s = ms // 1000
    if s < 60:
        return f"{s}s"
    if s < 3600:
        return f"{s // 60}m {s % 60}s"
    if s < 86400:
        return f"{s // 3600}h {s % 3600 // 60}m"
    return f"{s // 86400}d {s % 86400 // 3600}h"


def short_path(path: str) -> str:
    home = str(Path.home())
    return "~" + path[len(home):] if path.startswith(home) else path


def base_url(host: str, port: int) -> str:
    return f"http://{'127.0.0.1' if host in ('0.0.0.0', '::') else host}:{port}"


def mac_label(chip: str, mac_gb: int) -> str:
    """`M3 Ultra 96 GB` from sysctl's `Apple M3 Ultra`."""
    chip = chip.removeprefix("Apple ").strip()
    return f"{chip} {mac_gb} GB" if chip and chip != "?" else f"a {mac_gb} GB Mac"


def model_choices(names: list[str], mac_gb: int, label: str, states: dict[str, str], recommended: Optional[str],
                  other_bit_widths: Optional[dict[str, list[str]]] = None) -> str:
    """What `lmk up` asks on its first run and with --choose (design 2026-12-08-model-list): newest on top, the
    recommendation marked on its own row. `states`: name -> downloaded / partly downloaded / not downloaded."""
    from lmk.models import context_on, table_on_ssd

    def short_ctx(n: int) -> str:
        return f"{n / 1e6:.0f}M ctx" if n >= 1_000_000 else f"{n // 1000}k ctx"

    width = max(len(n) for n in names)
    ctx = {n: short_ctx(context_on(TESTED_MODELS[n], mac_gb)) for n in names}
    ctx_width = max(len(c) for c in ctx.values())
    state = {n: "" if states.get(n, "not downloaded") == "not downloaded" else states[n] for n in names}
    state_width = max(len(s) for s in state.values())
    rows = []
    for i, name in enumerate(names, 1):
        m = TESTED_MODELS[name]
        notes = [m.good_for.split(";")[0].replace("`", "")]
        in_memory = m.size_gb
        if table_on_ssd(m, mac_gb):   # the column is what the model holds in memory; the download is larger
            in_memory -= m.ngram_table_gb
            notes.append(f"{round(m.size_gb)}G download, {round(m.ngram_table_gb)}G of it stays on SSD")
        if name == recommended:
            notes.append(f"recommended for {label}")
        # owner, 2026-12-10: rows short enough not to wrap — 32G, 1M ctx, the download state before the words
        where = f"{state[name]:<{state_width}} -- " if state_width else ""
        rows.append(f"  {i:>2}  {name:<{width}}  {round(in_memory):>3}G  {ctx[name]:>{ctx_width}}   {where}" + " · ".join(notes))
    also = ["      also: " + " · ".join(f"{o} {round(TESTED_MODELS[o].size_gb)}G" for o in others) + "   (type a name)"
            for name, others in (other_bit_widths or {}).items()]
    return "\n".join([
        f"This Mac has {mac_gb} GB. Tested models that fit:", "",
        *rows, *also, "",
        "  The size is what the model holds in memory while it runs, about its download.",
        "  ctx is how long a conversation can get on this Mac, worked out from its memory — we measured",
        "  on one Mac, an M3 Ultra with 96 GB. What each model is like: https://github.com/seabit-ai/lmk#models"])


UNNAMED = "(unnamed)"
UNNAMED_NOTE = ("  (unnamed): the client did not say who it is. It can, with two optional request headers —\n"
                "  X-Lmk-Purpose (turn, groom, …) and X-Lmk-Ref-Id (its own reference for the call).")


def _who(r: dict) -> str:
    return " · ".join(x for x in (r.get("purpose"), r.get("ref_id")) if x) or UNNAMED


def _prompt(r: dict) -> str:
    cached = r.get("cached_tokens")
    return f"{r.get('prompt_tokens', 0):,} prompt" + (f" ({cached:,} cached)" if cached is not None else "")


def _rate(r: dict) -> str:
    rate = r.get("decode_tokens_per_s")
    return f"{r.get('completion_tokens', 0):,} tokens" + (f" at {rate:.0f}/s" if rate else "")


def _request_rows(status: dict) -> list[tuple[str, str, str, str]]:
    """(state, detail, who, what) for every request lmk holds: running first, then the queue."""
    rows = []
    for r in status.get("in_flight") or []:
        state, took = r.get("state") or "starting", human_duration(r.get("running_ms", 0))
        prefill = r.get("prefill")
        if state == "prefill" and prefill and prefill.get("total"):
            # the engine counts `processed` over the part it reads, its cached part excluded
            done, cached = prefill["processed"], prefill.get("cached", 0)
            reading = max(prefill["total"] - cached, 1)
            rows.append(("prefill", f"{done * 100 // reading}%", _who(r),
                         f"{done:,} / {reading:,} · {cached:,} cached · {took}"))
        elif state == "decode":
            rows.append(("decode", r.get("part") or "", _who(r), f"{_prompt(r)} · {_rate(r)} · {took}"))
        else:
            rows.append((state, "", _who(r), f"{_prompt(r)} · {took}"))
    for w in status.get("waiting") or []:
        rows.append(("queued", "", _who(w), f"{human_duration(w.get('waited_ms', 0))} · {w.get('reason')}"))
    return rows


CHECKPOINT_STEP = 256   # the engine stores a prompt's state on 256-token boundaries (research LMK-002)


def _took(ms: int) -> str:
    return f"{ms / 1000:.1f}s" if ms < 60_000 else human_duration(ms)


def _outcome(f: dict) -> str:
    """A warmup's worth is the reading it took off the next request's first token: say how much, how long.
    Only what lands in a checkpoint counts — the last one sits at floor256(prompt − 1) (research LMK-002);
    the tail past it is read and thrown away."""
    outcome, took = f.get("outcome") or "?", f.get("total_ms")
    if took is None:
        return outcome
    if outcome == "warmed":
        stored = ((f.get("prompt_tokens") or 0) - 1) // CHECKPOINT_STEP * CHECKPOINT_STEP
        new = stored - (f.get("cached_tokens") or 0)
        return f"already warm · {_took(took)}" if new <= 0 else f"warmed {new:,} new tokens in {_took(took)}"
    if outcome == "yielded":
        return f"yielded after {_took(took)}"
    return outcome


def _finished_line(f: dict, who_width: int) -> str:
    first = f.get("first_token_ms")
    parts = [_prompt(f)]
    if first is not None:
        parts.append(f"first token {first / 1000:.1f}s")
    if f.get("completion_tokens"):
        parts.append(_rate(f))
    parts += [_outcome(f), f"{human_duration(f.get('ago_ms', 0))} ago"]
    return f"  {_who(f):<{who_width}}  " + " · ".join(parts)


def _head_from(weights: str | None) -> str:
    """Where a repo / path model's draft head came from; tested models have none to say (their page does)."""
    if not weights:
        return ""
    return {"model": ", the model's own head", "official": ", lmk's copy of the original Qwen3.8-27B head"}.get(weights, f", head from {weights}")


def model_settings(model: dict) -> str:
    """The switches a user can set, each stated even when off: a reader must be able to tell
    'off' from 'this lmk does not have it' (explicit over short). `model` is the status document's."""
    thinking = "on" if model.get("thinking") else "off"
    effort, levels = model.get("reasoning_effort"), model.get("reasoning_effort_levels") or []
    if model.get("thinking") and effort and levels:
        # the level, where it came from, and what else this model takes: nobody should need the model card to
        # learn that levels exist (owner, 2026-12-07: "hard to find and hard to config")
        others = " / ".join(level for level in levels if level != effort)
        source = "set in config" if model.get("reasoning_effort_set") else "the model's default"
        thinking += f", effort {effort} ({source}" + (f"; model.reasoning_effort also takes {others})" if others else ")")
    elif effort:
        thinking += f" (effort {effort})"
    speculative = "on" if model.get("speculative_decoding") else "off"
    if model.get("speculative_decoding") and model.get("draft_kind"):
        speculative += f" ({model['draft_kind']}" + _head_from(model.get("draft_weights")) + ")"
    kv = f"{model.get('kv_cache_bits', 16)}-bit"
    if model.get("kv_cache_bits_auto"):
        kv += f" (automatic for a {model['mac_memory_gb']} GB Mac)"
    elif "kv_cache_bits_auto" in model:
        kv += " (set in config)"
    return (f"thinking {thinking} · KV cache {kv} · "
            f"speculative decoding {speculative}")


def status_block(status: dict, url: str) -> str:
    model = status["model"]
    context = f"{model['context_length']:,} tokens"
    requested = model.get("requested_context_length")
    if requested and model["context_length"] < requested:
        context += f" (asked for {requested:,}; lowered to fit this Mac's memory)"
    lines = [f"✓ lmk is up    {url}/v1   (OpenAI-compatible)",
             f"  model      {model['id']} · {', '.join(model.get('input_modalities') or ['text'])} in · {context}"]
    if "thinking" in model:
        lines.append(f"  settings   {model_settings(model)}")
    projected = model.get("experimental_speed_projection")
    if projected:
        from lmk.projection import describe

        lines.append(f"  experimental speed projection   {describe(projected)}")
    draft = status.get("draft")
    if draft is not None:
        if draft.get("drafted"):
            rate = draft["accepted"] / draft["drafted"]
            per_round = (draft["accepted"] + draft["rounds"]) / max(1, draft["rounds"])
            lines.append(f"  draft      {rate:.0%} of drafted tokens accepted ({draft['accepted']:,} of {draft['drafted']:,}) · "
                         f"{per_round:.1f} tokens per round")
        else:
            lines.append("  draft      no tokens drafted yet")
    if model["id"] in TESTED_MODELS:
        lines.append(f"  about it   {model_page_url(model['id'])}")
    if "sampling_defaults" in status:
        lines.append(f"  sampling   {describe_sampling(status['sampling_defaults'])}   "
                     "(the model's generation_config; a request may override)")
    memory = status.get("memory")
    if memory:
        lines.append(f"  memory     pressure: {memory['pressure']} · {memory['free_percent']}% of "
                     f"{human_bytes(memory['total_bytes'])} free · lmk holds {human_bytes(memory['lmk_gpu_bytes'])}")
        on_ssd = model.get("ngram_table_on_ssd_bytes")
        if on_ssd:
            why = f"automatic for a {model['mac_memory_gb']} GB Mac" if model.get("ngram_table_auto") and model.get("mac_memory_gb") else "set in config"
            lines[-1] += f" · {human_bytes(on_ssd)} of the model stays on SSD (its n-gram table; {why})"
    cache, totals = status.get("cache"), status.get("totals") or {}
    if cache:
        # cache.max_size is one limit for every model's records: the first pair is the whole directory,
        # the split in brackets says whose they are
        other = cache.get("other_models_bytes") or 0
        line = (f"  cache      {human_bytes(cache['used_bytes'] + other)} of {human_bytes(cache['max_bytes'])} in "
                f"{short_path(str(Path(cache['dir']).parent))}")
        if other:
            line += f" (this model {human_bytes(cache['used_bytes'])} · other models {human_bytes(other)})"
        if totals.get("prompt_tokens"):
            # a ratio, with both of its numbers: the size of the cache alone does not say whether it works
            line += (f" · since start {totals['cached_tokens'] * 100 // totals['prompt_tokens']}% of prompt tokens "
                     f"came from it ({totals['cached_tokens']:,} of {totals['prompt_tokens']:,})")
        if cache.get("evicted_bytes"):
            # a full cache trades oldest entries for new ones; conversations idle the longest re-read coldest
            line += f" · full: evicted {human_bytes(cache['evicted_bytes'])} since start"
        lines.append(line)
        if cache.get("disk_low"):
            lines.append("             the disk has less than 10 GB free — lmk has stopped adding to the cache")
    requests = status.get("requests")
    if requests:
        line = (f"  requests   answering {requests['answering']} of {requests['max_parallel']} · "
                f"waiting {requests['waiting']} of {requests['max_queue']}")
        if requests.get("token_budget"):
            line += f" · tokens in memory {requests['tokens_in_memory']:,} of {requests['token_budget']:,}"
        lines.append(line)
    since = [f"{totals[k]:,} {k}" for k in ("answered", "refused", "failed", "cancelled") if k in totals]
    lines.append("  since start  " + " · ".join(since + [f"up {human_duration(status.get('uptime_ms', 0))}",
                                                           f"build {status.get('build', '?')}"]))
    lines.append("")
    rows = _request_rows(status)
    if rows:
        who_width = min(40, max(len(r[2]) for r in rows))
        lines += [f"  {state:<8} {detail:<10} {who:<{who_width}}  {what}" for state, detail, who, what in rows]
    else:
        lines.append("  idle — no requests")
    recent = status.get("recent") or []
    if recent:
        who_width = min(40, max(len(_who(f)) for f in recent))
        lines += ["", "  just finished"] + [_finished_line(f, who_width) for f in recent]
    everyone = (status.get("in_flight") or []) + (status.get("waiting") or []) + recent
    if any(_who(r) == UNNAMED for r in everyone):
        lines += ["", UNNAMED_NOTE]
    return "\n".join(lines)


# One observed agent step wrote 15,698 tokens, thinking included (research/2026-09-20-thinking-length, THK-004);
# the 8192 in OpenClaw's own local-model template would have cut it off.
OPENCLAW_MAX_TOKENS = 32768


def connect_block(url: str, model: dict) -> str:
    """`model` is the `model` object of /lmk/v1/status."""
    model_id = model["id"]
    modalities = ", ".join(f'"{m}"' for m in (model.get("input_modalities") or ["text"]))
    return "\n".join([
        "  Point your agent at it — any OpenAI-compatible client:",
        f"    base URL   {url}/v1",
        f"    model      {model_id}",
        "    API key    anything (lmk does not check it)",
        "",
        "  OpenClaw — merge this into ~/.openclaw/openclaw.json, then pick the model "
        f"lmk/{model_id}:",
        "    models: {",
        '      mode: "merge",',
        "      providers: {",
        "        lmk: {",
        f'          baseUrl: "{url}/v1",',
        '          apiKey: "lmk",',
        '          api: "openai-completions",',
        "          models: [{",
        f'            id: "{model_id}",',
        f'            name: "{model_id} (lmk)",',
        "            reasoning: false,",
        f"            input: [{modalities}],",
        "            cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 },",
        f"            contextWindow: {model['context_length']},",
        f"            maxTokens: {OPENCLAW_MAX_TOKENS},",
        "          }],",
        "        },",
        "      },",
        "    },",
        "",
        "  kitten — put this in .kitten/config.yaml:",
        "    providers:",
        "      lmk:",
        f"        base_url: {url}",
        "    model_aliases:",
        f'      local: "lmk:{model_id}"',
        "",
        f"  {FIRST_REQUEST_NOTE}",
        "  It starts by itself at login. Check on it: lmk status   Stop it: lmk down",
    ])


def log_line(raw: str) -> str:
    """One line of lmk.jsonl → `HH:MM:SS LEVEL Event  message  key=value …`"""
    import datetime

    try:
        rec = json.loads(raw)
    except ValueError:
        return raw.rstrip("\n")
    when = datetime.datetime.fromtimestamp(rec.pop("time_ms", 0) / 1000).strftime("%H:%M:%S")
    level, event, msg = rec.pop("level", "INFO"), rec.pop("event", "?"), rec.pop("msg", "")
    rest = "  ".join(f"{k}={v}" for k, v in rec.items())
    return f"{when} {level:<5} {event}  {msg}" + (f"  {rest}" if rest else "")
