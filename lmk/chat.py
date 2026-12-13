"""One chat completion, as a stream of OpenAI-shaped chunks (design §5).

lmk's additions ride inside the shape so that stock OpenAI clients keep working:
  - cache hits:        usage.prompt_tokens_details.cached_tokens  (the standard field)
  - reasoning:         delta.reasoning_content
  - prefill progress:  a chunk with `choices: []` and an `lmk.prefill` object
"""
import json
import uuid
from dataclasses import dataclass
from typing import Callable, Optional

from lmk import log
from lmk.clock import get_current_clock
from lmk.chatformat import ImageInputError, split_images
from lmk.engine import Engine, Preflight
from lmk.sampling import get_current_seed_source, parse_sampling
from lmk.splitter import Markers, OutputSplitter
from lmk.stopmatch import StopMatcher


@dataclass(frozen=True)
class CallerIdentity:
    """Who is calling and why (wish list WISH-007). All optional; absent is logged as absent."""
    purpose: Optional[str] = None
    ref_id: Optional[str] = None
    traceparent: Optional[str] = None


class ClientGone(Exception):
    """Raised by the chunk sink when the client disconnected: that IS the cancel signal."""


def prepare_messages(engine: Engine, body: dict) -> tuple[list[dict], list[str]]:
    """Everything that can reject a request, done BEFORE any response byte is
    sent (a streamed reply cannot turn into a 400 halfway)."""
    messages, images = split_images(body.get("messages") or [])
    if images and "image" not in engine.input_modalities():
        raise ImageInputError("the resident model does not take images")
    return messages, images


@dataclass
class PreparedChat:
    """The request rendered and measured — everything the admission queue needs to know,
    done once and handed on to run_chat / run_warmup."""
    prompt: str
    images: list
    tools: Optional[list]
    max_tokens: Optional[int]
    preflight: Preflight
    sampling: dict            # engine kwargs (lmk.sampling); never stop_strings — see stop_strings below
    stop_strings: list[str]   # OpenAI `stop`, matched by lmk on the answer part only (lmk.stopmatch)
    ignored_params: list[str]  # request fields lmk understood but cannot honour (logged, not refused)
    seed_from: Optional[str] = None  # "request" / "lmk" (drawn: the request named none) / "greedy"; None for a warmup
    marker_texts: int = 0     # marker spellings inside message content that were kept as text (chatformat.tokens)

    def tokens_needed(self, context_length: int) -> int:
        """Its share of the KV memory: the prompt plus what it may write, capped by the window."""
        return min(self.preflight.prompt_tokens + (self.max_tokens or context_length), context_length)


def prepare_chat(engine: Engine, body: dict, warmup: bool = False) -> PreparedChat:
    messages, images = prepare_messages(engine, body)
    tools = body.get("tools") or None
    if warmup:
        messages = list(messages)
        if not messages or messages[-1].get("role") != "user":
            # chat templates want a user turn to close on; keep it tiny so the fork
            # point stays inside the last cache block
            messages.append({"role": "user", "content": "."})
    prompt = engine.chat_format().render(messages, tools)
    max_tokens = 1 if warmup else (body.get("max_tokens") or body.get("max_completion_tokens"))
    sampling, ignored = parse_sampling(body, engine.sampling_defaults())
    stop_strings = sampling.pop("stop_strings", [])
    seed_from = None
    if not warmup:
        # every sampled answer has a known seed, so any answer can be replayed (design 2026-09-26-sampling-seed);
        # a greedy one (temp 0, or no temperature at all: the engine's default) has no randomness to seed
        if sampling.get("temp", 0) == 0:
            seed_from = "greedy"
            sampling.pop("seed", None)
        elif "seed" in sampling:
            seed_from = "request"
        else:
            seed_from = "lmk"
            sampling["seed"] = get_current_seed_source().draw()
    as_tokens = getattr(engine.chat_format(), "tokens", None)
    tokens, marker_texts = as_tokens(messages, tools, prompt) if as_tokens else (None, 0)
    preflight = engine.preflight(prompt, images) if tokens is None else engine.preflight(prompt, images, tokens=tokens)
    return PreparedChat(prompt=prompt, images=images, tools=tools, max_tokens=max_tokens,
                        preflight=preflight, sampling=sampling, stop_strings=stop_strings,
                        ignored_params=ignored, seed_from=seed_from, marker_texts=marker_texts)


# design 2026-09-26-context-check: a mean surprise (nats per prompt token, teacher-forced) above this says the
# model did not recognise its own conversation. None until the normal band is measured (research
# 2026-09-26-context-check): until then the numbers are logged and nothing is flagged.
CONTEXT_SURPRISE_WARN_MEAN: Optional[float] = None
CONTEXT_SURPRISE_MIN_TOKENS = 32  # fewer scored tokens than this is too little to judge by


def check_targets(fmt, prepared: "PreparedChat") -> Optional[list[int]]:
    """The model's own earlier turns in the prompt: what the context check scores. None (the engine then scores the
    segment's tail) when the family's turn markers are not known or the prompt has images."""
    indices = getattr(fmt, "assistant_token_indices", None)
    if indices is None or prepared.images or not prepared.preflight.tokens:
        return None
    return indices(prepared.preflight.tokens)


def context_fields(check: Optional[dict]) -> dict:
    """The engine's context check as LmkChatDone / LmkWarmupDone fields; nothing when the engine made none."""
    if not check:
        return {}
    return {"restoreSource": check.get("restore_source"), "restoredTokens": check.get("restored_tokens"),
            # matched = how far token identity against the cache index went, checkpoints ignored.
            # matched << prompt: the prompt diverged there (go diff the client's last deep-hit request);
            # restored << matched: retention or checkpoint granularity (research 2026-10-09 PCM-007)
            "matchedTokens": check.get("matched_tokens"),
            "hotTrimmedTokens": check.get("hot_trimmed_tokens"),
            "promptSurpriseMean": check.get("surprise_mean"), "promptSurpriseP90": check.get("surprise_p90"),
            "promptSurpriseMax": check.get("surprise_max"), "promptSurpriseTokens": check.get("scored_tokens"),
            "promptSurpriseMs": check.get("ms"), "promptSurpriseScored": check.get("scored"),
            "promptSurpriseUnsupported": check.get("unsupported")}


def cache_fields(engine: Engine) -> dict:
    """The cache store's lifetime counters on every Done line: the log then shows eviction
    pressure around any miss without a separate event stream (research 2026-10-09 PCM-005).
    cacheEvictedMib staying 0 is the evidence that a short restore was NOT eviction's doing."""
    stats = engine.cache_stats() or {}
    if "used_bytes" not in stats:
        return {}
    return {"cacheUsedMib": round(stats["used_bytes"] / 1048576, 1),
            "cacheEvictedMib": round(stats.get("evicted_bytes", 0) / 1048576, 1),
            "cacheOtherModelsMib": round(stats.get("other_models_bytes", 0) / 1048576, 1)}


def warn_if_surprised(check: Optional[dict], identity: "CallerIdentity") -> None:
    if CONTEXT_SURPRISE_WARN_MEAN is None or not check or check.get("surprise_mean") is None:
        return
    if (check.get("scored_tokens") or 0) < CONTEXT_SURPRISE_MIN_TOKENS:
        return
    if check["surprise_mean"] > CONTEXT_SURPRISE_WARN_MEAN:
        log.warn("LmkContextSurprising", "the model predicted its own prompt far worse than usual",
                 purpose=identity.purpose, refId=identity.ref_id, promptSurpriseMean=check["surprise_mean"],
                 warnAbove=CONTEXT_SURPRISE_WARN_MEAN, restoreSource=check.get("restore_source"),
                 restoredTokens=check.get("restored_tokens"), promptSurpriseTokens=check.get("scored_tokens"))


def run_chat(engine: Engine, body: dict, identity: CallerIdentity,
             emit: Callable[[dict], None], on_progress: Callable[[dict], None] = lambda _: None,
             prepared: Optional[PreparedChat] = None, overlap: Callable[[], dict] = lambda: {}) -> dict:
    """`overlap()`: fields for LmkChatDone saying which other requests shared the engine with this one."""
    clock = get_current_clock()
    started = clock.mono_ms()
    fmt = engine.chat_format()
    prepared = prepared or prepare_chat(engine, body)
    tools, max_tokens, images, prompt = prepared.tools, prepared.max_tokens, prepared.images, prepared.prompt

    completion_id = "chatcmpl-" + uuid.uuid4().hex[:24]
    base = {"id": completion_id, "created": clock.wall_ms() // 1000, "model": engine.loaded_model().id}
    state = {"cancelled": False, "stopped": False, "first_ms": None, "calls": [], "text": [], "reasoning": [],
             "generate_called_ms": None, "restore_ms": None}

    def send(chunk: dict) -> None:
        if state["cancelled"]:
            return
        try:
            emit({**base, **chunk})
        except ClientGone:
            state["cancelled"] = True

    def delta(d: dict, finish: Optional[str] = None) -> None:
        if state["first_ms"] is None and ("content" in d or "reasoning_content" in d or "tool_calls" in d):
            state["first_ms"] = clock.mono_ms() - started
        send({"object": "chat.completion.chunk",
              "choices": [{"index": 0, "delta": d, "finish_reason": finish}]})

    def on_prefill(processed: int, total: int, cached: int) -> bool:
        if state["restore_ms"] is None and state["generate_called_ms"] is not None:
            # from handing the request to the engine until it starts reading the uncached part:
            # the cached part coming back from disk (plus the wait for the engine's scheduler)
            state["restore_ms"] = clock.mono_ms() - state["generate_called_ms"]
        progress = {"processed": processed, "total": total, "cached": cached}
        on_progress({"prefill": progress})
        send({"object": "lmk.prefill", "choices": [], "lmk": {"prefill": progress}})
        return not state["cancelled"]

    def emit_text(t: str) -> None:
        state["text"].append(t)
        delta({"content": t})

    stop_matcher = StopMatcher(prepared.stop_strings, emit_text)

    def on_text(t: str) -> None:
        if not state["stopped"] and stop_matcher.write(t):
            state["stopped"] = True

    def on_reasoning(t: str) -> None:
        state["reasoning"].append(t)
        delta({"reasoning_content": t})

    def on_tool_block(block: str) -> None:
        try:
            state["calls"].append(fmt.parse_tool_call(block, tools))
        except Exception as e:  # a malformed call must not vanish: surface what the model wrote
            log.warn("LmkToolCallParseFailed", "could not parse a tool-call block; passing it through as text",
                     refId=identity.ref_id, error=repr(e))
            on_text(f"{fmt.tool_call_start}{block}{fmt.tool_call_end}")

    request_id = identity.ref_id or completion_id
    state["generate_called_ms"] = clock.mono_ms()
    if prepared.ignored_params:
        log.warn("LmkParamIgnored", "request fields the engine cannot honour", purpose=identity.purpose,
                 refId=identity.ref_id, params=prepared.ignored_params)
    generation = engine.generate(prompt, max_tokens=max_tokens, request_id=request_id, on_prefill=on_prefill,
                                 images_b64=images, tokens=prepared.preflight.tokens, sampling=prepared.sampling,
                                 check_targets=check_targets(fmt, prepared))
    delta({"role": "assistant"})
    splitter = OutputSplitter(Markers(fmt.tool_call_start, fmt.tool_call_end, fmt.think_open, fmt.think_close),
                              fmt.starts_in_reasoning(prompt), on_reasoning, on_text, on_tool_block)
    decode_seen = {"first_ms": None, "sent_ms": None}
    for piece in generation:
        splitter.write(piece)
        on_progress({"decode": {"part": splitter.part, "completion_tokens": generation.stats.completion_tokens}})
        report_decode(decode_seen, splitter.part, generation.stats.completion_tokens, send)
        if state["cancelled"] or state["stopped"]:
            generation.pieces.close()  # stops the engine's generator
            break
    splitter.close()
    if not state["stopped"]:
        stop_matcher.close()

    tool_calls = [{"index": i, "id": "call_" + uuid.uuid4().hex[:16], "type": "function",
                   "function": {"name": c["name"], "arguments": json.dumps(c.get("arguments") or {}, ensure_ascii=False)}}
                  for i, c in enumerate(state["calls"])]
    for call in tool_calls:
        delta({"tool_calls": [call]})
    stats = generation.stats
    if tool_calls:
        finish = "tool_calls"
    elif max_tokens and stats.completion_tokens >= max_tokens:
        finish = "length"
    else:
        finish = "stop"
    delta({}, finish)
    usage = {"prompt_tokens": stats.prompt_tokens, "completion_tokens": stats.completion_tokens,
             "total_tokens": stats.prompt_tokens + stats.completion_tokens,
             "prompt_tokens_details": {"cached_tokens": stats.cached_tokens}}
    # lmk's own timing next to the standard usage: how long the cached part took to come back, and from
    # where — "disk", "hot" (still in memory from the last request) or "none" (what a client cannot see
    # from outside; `lmk bench` reads both)
    lmk_fields = {"restore_ms": state["restore_ms"], "first_token_ms": state["first_ms"],
                  "restore_source": (stats.context_check or {}).get("restore_source"),
                  "seed": prepared.sampling.get("seed")}
    if stats.draft_drafted is not None:
        lmk_fields.update(draft_accepted=stats.draft_accepted, draft_drafted=stats.draft_drafted)
    send({"object": "chat.completion.chunk", "choices": [], "usage": usage, "lmk": lmk_fields})

    total_ms = clock.mono_ms() - started
    log.info("LmkChatDone", "chat completion finished",
             purpose=identity.purpose, refId=identity.ref_id, traceparent=identity.traceparent,
             promptTokens=stats.prompt_tokens, cachedTokens=stats.cached_tokens,
             # what the queue believed before admission, next to what the engine then found: if these
             # drift apart, rule 2 of the queue is judging "long" and "short" wrongly
             uncachedEstimate=prepared.preflight.uncached_tokens,
             uncachedActual=stats.prompt_tokens - stats.cached_tokens,
             completionTokens=stats.completion_tokens, toolCalls=len(tool_calls),
             markerTextsInContent=prepared.marker_texts,
             restoreMs=state["restore_ms"], ttftMs=state["first_ms"], totalMs=total_ms, finishReason=finish, cancelled=state["cancelled"],
             sampling={k: v for k, v in prepared.sampling.items() if k != "seed"}, stop=prepared.stop_strings or None,
             seed=prepared.sampling.get("seed"), seedFrom=prepared.seed_from, **overlap(),
             draftAccepted=stats.draft_accepted, draftDrafted=stats.draft_drafted,
             **context_fields(stats.context_check), **cache_fields(engine))
    warn_if_surprised(stats.context_check, identity)
    return {"id": completion_id, "finish_reason": finish, "usage": usage, "tool_calls": tool_calls,
            "content": "".join(state["text"]), "reasoning_content": "".join(state["reasoning"]),
            "base": base, "cancelled": state["cancelled"], "lmk": lmk_fields}


# How often a stream carries decode progress (kitten design 2026-09-24-llm-progress §1.8:
# decode reports once a second; prefill reports once per engine step).
DECODE_PROGRESS_EVERY_MS = 1000


def report_decode(seen: dict, part: str, completion_tokens: int, send: Callable[[dict], None]) -> None:
    """An `lmk.decode` chunk when the first token is out, then at most once a second — riding the
    stream with `choices: []` like `lmk.prefill`, so stock OpenAI clients skip it."""
    now = get_current_clock().mono_ms()
    if seen["first_ms"] is None:
        seen["first_ms"] = now
    elif now - seen["sent_ms"] < DECODE_PROGRESS_EVERY_MS:
        return
    seen["sent_ms"] = now
    elapsed_ms = now - seen["first_ms"]
    rate = round(completion_tokens / (elapsed_ms / 1000), 1) if elapsed_ms > 0 and completion_tokens >= 2 else None
    send({"object": "lmk.decode", "choices": [],
          "lmk": {"decode": {"part": part, "completion_tokens": completion_tokens, "tokens_per_s": rate}}})


def run_warmup(engine: Engine, body: dict, identity: CallerIdentity,
               prepared: Optional[PreparedChat] = None, should_yield: Callable[[], bool] = lambda: False,
               on_progress: Callable[[dict], None] = lambda _event: None) -> dict:
    """Prefill a prefix into the cache without generating an answer (wish list
    WISH-019). The caller sends the part it wants warm — typically system +
    tools. A later request that starts the same way restores from the largest
    checkpointed 256-token boundary inside the shared prefix (research LMK-002).

    Checked after every prefill step: once `should_yield` says a request wants the
    engine, the warmup stops there. The steps already read stay cached (research
    2026-09-24-prewarm PW-001), so the next warmup of the same prefix carries on.
    """
    clock = get_current_clock()
    started = clock.mono_ms()
    prepared = prepared or prepare_chat(engine, body, warmup=True)
    request_id = identity.ref_id or "warmup-" + uuid.uuid4().hex[:16]
    yielded = {"at": None}

    def on_prefill(processed: int, total: int, cached: int) -> bool:
        on_progress({"prefill": {"processed": processed, "total": total, "cached": cached}})
        if should_yield():
            yielded["at"] = processed
            return False
        return True

    generation = engine.generate(prepared.prompt, max_tokens=1, request_id=request_id, on_prefill=on_prefill,
                                 images_b64=prepared.images, tokens=prepared.preflight.tokens,
                                 check_targets=check_targets(engine.chat_format(), prepared))
    for _ in generation:
        pass
    stats = generation.stats
    total_ms = clock.mono_ms() - started
    outcome = "done" if yielded["at"] is None else "yielded"
    log.info("LmkWarmupDone", "prefix warmed" if outcome == "done" else "warmup yielded to a request",
             purpose=identity.purpose or "warmup", refId=identity.ref_id, traceparent=identity.traceparent,
             outcome=outcome, promptTokens=stats.prompt_tokens, cachedTokens=stats.cached_tokens,
             yieldedAtTokens=yielded["at"], totalMs=total_ms,
             **context_fields(stats.context_check), **cache_fields(engine))
    warn_if_surprised(stats.context_check, identity)
    return {"outcome": outcome, "prompt_tokens": stats.prompt_tokens, "cached_tokens": stats.cached_tokens,
            "total_ms": total_ms}
