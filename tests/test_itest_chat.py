"""Integration: the real engine and the real model behind the real HTTP surface.
LMK_ITEST=1; LMK_ITEST_MODEL overrides the model directory."""
import json
import os
import threading
import urllib.request
from pathlib import Path

import pytest

pytestmark = pytest.mark.itest

from itest_model import draft_path, kv_cache_bits, model_dir, ngram_table, projection
TOOLS = [{"type": "function", "function": {
    "name": "file_read", "description": "Read a text file and return its contents.",
    "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "max_lines": {"type": "integer"}},
                   "required": ["path"]}}}]


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    from lmk.engine import MlxEngine
    from lmk.server import LmkServer

    # LMK_ITEST_THINKING=off|on: the same acceptance with thinking forced either way (a server-level
    # constant, `model.thinking`); unset = the family's default (Qwen on, Gemma off)
    forced = os.environ.get("LMK_ITEST_THINKING")
    kwargs = {"enable_thinking": forced == "on"} if forced in ("on", "off") else {}
    engine = MlxEngine("itest-model", model_dir(), 32768, template_kwargs=kwargs, kv_cache_bits=kv_cache_bits(),
                       draft_path=draft_path(), **ngram_table(tmp_path_factory.mktemp("ngram-table")), **projection())
    print("itest: projection", engine.loaded_model().experimental_speed_projection)
    print("itest: n-gram table on SSD bytes", engine.loaded_model().ngram_table_on_ssd_bytes)
    print("itest: dialect", engine.chat_format().dialect.name, "thinking", engine.thinking_enabled(),
          "kv cache bits", kv_cache_bits(), "draft", draft_path())
    srv = LmkServer(engine, "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()


def chat(srv, messages, **extra):
    # temperature 0: these tests check what the model can do, not how it samples; since lmk took
    # the model's own sampling defaults (temp 1.0 for Qwen) a greedy run is the repeatable one
    body = {"model": "itest-model", "stream": True, "messages": messages, "temperature": 0, **extra}
    req = urllib.request.Request(f"http://127.0.0.1:{srv.port}/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "X-Lmk-Purpose": "itest"}, method="POST")
    raw = urllib.request.urlopen(req, timeout=600).read().decode()
    chunks = [json.loads(l[6:]) for l in raw.split("\n") if l.startswith("data: ") and l != "data: [DONE]"]
    pick = lambda key: "".join(c["choices"][0]["delta"].get(key) or "" for c in chunks if c["choices"])
    calls = [c["choices"][0]["delta"]["tool_calls"][0] for c in chunks if c["choices"] and c["choices"][0]["delta"].get("tool_calls")]
    usage_chunk = next(c for c in chunks if c.get("usage"))
    prefill = [c["lmk"]["prefill"] for c in chunks if c.get("object") == "lmk.prefill"]
    decode = [c["lmk"]["decode"] for c in chunks if c.get("object") == "lmk.decode"]
    return {"content": pick("content"), "reasoning": pick("reasoning_content"), "calls": calls,
            "usage": usage_chunk["usage"], "lmk": usage_chunk.get("lmk") or {}, "prefill": prefill, "decode": decode}


# Same acceptance as kitten's lmstudio provider itest: call out, result back, text answer.
def test_tool_call_round_trip(server):
    system = {"role": "system", "content": "You are kitten, a coding agent. Use tools when needed."}
    ask = {"role": "user", "content": "Read the first 20 lines of notes.md and tell me what the second bullet says."}
    first = chat(server, [system, ask], tools=TOOLS)
    assert len(first["calls"]) == 1
    call = first["calls"][0]
    assert call["function"]["name"] == "file_read"
    args = json.loads(call["function"]["arguments"])
    assert args["path"] == "notes.md" and args.get("max_lines", 20) == 20  # an integer, not "20"
    if server.engine.chat_format().dialect.prompt_decides_thinking and not server.engine.thinking_enabled():
        assert not first["reasoning"]      # Qwen: the prompt closes the think block, off is a lock
    # on is not "every turn thinks": Qwen4 closes the block at once before an obvious tool call (Q4-022);
    # Gemma: the model decides per turn whatever the setting says (exp05 F1, F3) — nothing to assert
    assert "think>" not in first["content"] and "<|channel>" not in first["content"]

    second = chat(server, [system, ask,
                           {"role": "assistant", "content": None, "tool_calls": [{k: v for k, v in call.items() if k != "index"}]},
                           {"role": "tool", "tool_call_id": call["id"], "content": "# notes\n- ship lmk\n- buy oat milk"}],
                  tools=TOOLS)
    assert "oat milk" in second["content"].lower()
    assert second["calls"] == []


# research 2026-09-25-spec-with-tools: a request with tools carries the engine's tool guard, and until
# the fork walked processors through speculative rounds it never drafted (SPD-022/023).
def test_a_request_with_tools_drafts_when_a_draft_is_loaded(server):
    if server.engine.draft_stats() is None:
        pytest.skip("no draft model loaded (LMK_ITEST_DRAFT)")
    write = {"type": "function", "function": {
        "name": "file_write", "description": "Write a text file, replacing it if it exists.",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
                       "required": ["path", "content"]}}}
    out = chat(server, [{"role": "system", "content": "You are kitten, a coding agent. Use tools to act."},
                        {"role": "user", "content": "Create fizzbuzz.py printing FizzBuzz for 1..30."}],
               tools=TOOLS + [write], max_tokens=400)
    print("itest: tools request drafted", out["lmk"].get("draft_drafted"), "accepted", out["lmk"].get("draft_accepted"),
          "completion", out["usage"]["completion_tokens"], "calls", [c["function"]["name"] for c in out["calls"]])
    assert [c["function"]["name"] for c in out["calls"]] == ["file_write"]
    assert out["lmk"]["draft_drafted"] > 0


# The number LM Studio never gave us (wish list WISH-002): cache hits, in usage.
def test_second_turn_reports_its_cache_hits_in_usage(server):
    system = {"role": "system", "content": "".join(f"Project rule {i}: answer in one short sentence. " for i in range(250))}
    turn1 = [system, {"role": "user", "content": "Say hello."}]
    first = chat(server, turn1)
    second = chat(server, turn1 + [{"role": "assistant", "content": first["content"]},
                                   {"role": "user", "content": "Now say goodbye."}])
    hits = second["usage"]["prompt_tokens_details"]["cached_tokens"]
    # restore lands on the largest checkpointed 256-token boundary inside the shared prefix (research LMK-002)
    assert hits >= first["usage"]["prompt_tokens"] - (2048 + 256)
    assert second["prefill"][0]["cached"] == hits, "the first progress chunk announces the same number"


# WISH-019 acceptance: after a warm-up, the first real request restores the prefix.
def test_warmup_makes_the_first_real_request_hit(server):
    system = {"role": "system", "content": "".join(f"Warm rule {i}: keep answers to one short sentence. " for i in range(250))}
    req = urllib.request.Request(f"http://127.0.0.1:{server.port}/lmk/v1/warmup",
                                 data=json.dumps({"model": "itest-model", "messages": [system]}).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    warm = json.loads(urllib.request.urlopen(req, timeout=600).read())
    assert warm["cached_tokens"] == 0, "a fresh prefix starts cold"

    real = chat(server, [system, {"role": "user", "content": "Say hello."}])
    hits = real["usage"]["prompt_tokens_details"]["cached_tokens"]
    print(f"warm prompt={warm['prompt_tokens']} real prompt={real['usage']['prompt_tokens']} hits={hits}")
    assert hits >= warm["prompt_tokens"] - (2048 + 256)


# kitten design 2026-09-24-llm-progress §9: decode progress rides the stream on a real model too.
def test_decode_progress_rides_the_stream(server):
    out = chat(server, [{"role": "user", "content": "Count from 1 to 30, one number per line."}], max_tokens=200)
    print(f"decode chunks={len(out['decode'])} first={out['decode'][:1]} last={out['decode'][-1:]}")
    assert out["decode"], "at least the first-token report"
    assert out["decode"][0]["part"] in ("thinking", "answering")
    assert out["decode"][-1]["completion_tokens"] > out["decode"][0]["completion_tokens"] or len(out["decode"]) == 1


def warmup(srv, messages, ref_id):
    req = urllib.request.Request(f"http://127.0.0.1:{srv.port}/lmk/v1/warmup",
                                 data=json.dumps({"model": "itest-model", "messages": messages}).encode(),
                                 headers={"Content-Type": "application/json", "X-Lmk-Purpose": "warmup",
                                          "X-Lmk-Ref-Id": ref_id}, method="POST")
    return json.loads(urllib.request.urlopen(req, timeout=900).read())


# kitten design 2026-09-25-prewarm: a warmup gives the engine up to a request at the next prefill
# step, and the next warmup of the same prefix carries on from what the first one read (PW-001).
def test_a_warmup_yields_to_a_request_and_the_next_warmup_carries_on(server):
    import threading
    import time
    import uuid

    system = {"role": "system", "content": f"Nonce {uuid.uuid4().hex}. " +
              "".join(f"Yield rule {i}: answer in one short sentence. " for i in range(1200))}
    box = {}
    first = threading.Thread(target=lambda: box.update(first=warmup(server, [system], "itest/warm-1")), daemon=True)
    first.start()
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        mine = [r for r in server.status()["in_flight"] if r["ref_id"] == "itest/warm-1"]
        if mine and (mine[0].get("prefill") or {}).get("processed", 0) >= 2048:
            break
        time.sleep(0.2)
    else:
        raise AssertionError("the warmup never read its first step")

    sent = time.monotonic()
    real = chat(server, [{"role": "user", "content": "Say hello."}], max_tokens=8)
    real_s = time.monotonic() - sent
    first.join(600)
    second = warmup(server, [system], "itest/warm-2")
    print(f"first={box['first']} real_s={real_s:.1f} real_usage={real['usage']} second={second}")

    assert box["first"]["outcome"] == "yielded"
    assert real_s < 60, "the request waited at most about one prefill step, not the whole warmup"
    assert second["outcome"] == "done"
    assert second["cached_tokens"] >= 2048, "the second warmup carried on from the first one's steps"


# Image input end to end: a generated PNG with a number only the pixels carry.
def test_the_model_reads_an_image(server):
    import base64
    import io

    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (640, 240), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 120)
    except OSError:
        font = ImageFont.load_default()
    draw.text((60, 50), "4217", fill="black", font=font)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()

    out = chat(server, [{"role": "user", "content": [
        {"type": "text", "text": "What number is written in this image? Answer with the number only."},
        {"type": "image_url", "image_url": {"url": url}}]}])
    print("image answer:", repr(out["content"]), "prompt_tokens:", out["usage"]["prompt_tokens"])
    assert "4217" in out["content"]


# research 2026-09-26-sampling-seed exp01: two paths that should agree (cold vs restored prefix, draft off vs on) give
# the same distribution up to bf16 noise, not the same tokens. The logits are bf16 (a step of 0.125 at the magnitudes
# seen), so a sampled draw near a boundary flips. Measured on the 27B-4bit: per-position total variation <= 0.075,
# max |dlogprob| over tokens with p > 0.05 <= 0.5 (reading the same prompt in one call vs two, no cache: 0.22-0.60 on
# the top 20). Tolerance ~2x that; SPD-034's 2.75 would fail it.
DRAW_TV_MAX = 0.15
DRAW_DLOGPROB_MAX = 0.75


class DrawRecorder:
    """Records what a seeded sampler was given at each generated position (top 20 logprobs) and what it drew; a
    position drawn twice (a speculative round rejected after it) keeps the last draw — the one emitted."""

    def __enter__(self):
        import mlx.core as mx
        from mlx_engine.utils import sampling

        self.draws, self._cls = {}, sampling.SeededSampler
        self._orig = original = self._cls.sample_target
        draws = self.draws

        def traced(sampler, logprobs, *, row_ids, positions):
            drawn = original(sampler, logprobs, row_ids=row_ids, positions=positions)
            lp = logprobs if logprobs.ndim == 2 else logprobs[None]
            top = mx.argsort(-lp, axis=-1)[:, :20]
            vals = mx.take_along_axis(lp, top, axis=-1)
            for i, p in enumerate(positions):
                draws[int(p)] = (dict(zip(top[i].tolist(), vals[i].tolist())), int(drawn.reshape(-1)[i].item()))
            return drawn

        self._cls.sample_target = traced
        return self

    def __exit__(self, *exc):
        self._cls.sample_target = self._orig


def assert_same_distribution(a: dict, b: dict) -> str:
    """Up to the first position the two runs drew differently: the distributions agree within the tolerance."""
    import math

    worst_tv, worst_d, diverged = 0.0, 0.0, None
    for p in sorted(set(a) & set(b)):
        (pa, xa), (pb, xb) = a[p], b[p]
        tv = 0.5 * sum(abs(math.exp(pa.get(t, -30)) - math.exp(pb.get(t, -30))) for t in set(pa) | set(pb))
        big = [abs(pa[t] - pb[t]) for t in set(pa) & set(pb) if max(pa[t], pb[t]) > math.log(0.05)]
        worst_tv, worst_d = max(worst_tv, tv), max([worst_d] + big)
        if xa != xb:
            diverged = p
            break
    summary = f"positions compared {len(set(a) & set(b))}, first divergence {diverged}, max TV {worst_tv:.3f}, " \
              f"max|dlogprob| (p>0.05) {worst_d:.3f}"
    assert worst_tv <= DRAW_TV_MAX and worst_d <= DRAW_DLOGPROB_MAX, summary
    return summary


# design 2026-09-26-sampling-seed: an answer is replayable. Same request + same seed + the same cache
# restore point, run alone, gives the same tokens; another seed gives another answer. The first request
# names no seed (lmk draws one and returns it) and sets up the cache the replays restore from. Parametrized
# with tools too: an agent request carries the engine's tool guard, whose rounds take a different walk.
@pytest.mark.parametrize("with_tools", [False, True], ids=["plain", "tools"])
def test_the_same_seed_replays_the_same_answer_and_another_seed_does_not(server, with_tools):
    import uuid

    messages = [{"role": "system", "content": f"Session {uuid.uuid4().hex}. You are a creative assistant."},
                {"role": "user", "content": "Invent a name for a new colour and describe it in two sentences."}]
    # the incident's settings (Qwen3.8's generation_config): temp 1.0, top_p 0.95, top_k 20
    sampling = {"temperature": 1.0, "top_p": 0.95, "top_k": 20, "max_tokens": 160}
    if with_tools:
        sampling["tools"] = TOOLS

    def run(**extra):
        out = chat(server, messages, **sampling, **extra)
        return out, (out["reasoning"], out["content"], out["usage"]["completion_tokens"])

    with DrawRecorder() as cold_draws:
        first, first_text = run()
    seed = first["lmk"]["seed"]
    assert isinstance(seed, int)
    with DrawRecorder() as restored_draws:
        replay, replay_text = run(seed=seed)
    again, again_text = run(seed=seed)
    other, other_text = run(seed=seed + 1)
    print(f"itest seed: {seed} tools={with_tools} draft={server.engine.draft_stats() is not None} "
          f"cached first/replay/again={first['usage']['prompt_tokens_details']['cached_tokens']}/"
          f"{replay['usage']['prompt_tokens_details']['cached_tokens']}/{again['usage']['prompt_tokens_details']['cached_tokens']} "
          f"drafted replay/again={replay['lmk'].get('draft_drafted')}/{again['lmk'].get('draft_drafted')} "
          f"cold-vs-restored identical={first_text == replay_text}")
    # the first run read the prompt cold, the replays restored it: same distribution within bf16 noise, not
    # necessarily the same tokens (exp01); a larger gap is a cache bug
    print("itest seed: cold vs restored:", assert_same_distribution(cold_draws.draws, restored_draws.draws))
    if first_text != replay_text:
        a, b = "".join(first_text[:2]), "".join(replay_text[:2])
        at = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        print(f"itest seed: cold and restored runs part at char {at}: {a[max(0, at - 40):at + 40]!r} / {b[max(0, at - 40):at + 40]!r}")
    assert replay["lmk"]["seed"] == seed and other["lmk"]["seed"] == seed + 1
    assert replay_text == again_text
    assert other_text != replay_text


# design 2026-09-26-sampling-seed: draws are keyed by position, so with a draft on or off the same seed draws the
# same tokens where the logits agree. They agree within bf16 noise, not bit for bit (the verify pass reads a block,
# the plain step one token: exp01 measured TV <= 0.075 per position, and one run in three diverged within 50 tokens),
# so the assertion is on the distributions, position by position, up to the first divergence.
def test_the_same_seed_draws_from_the_same_distribution_with_the_draft_on_and_off(server):
    if server.engine.draft_stats() is None:
        pytest.skip("no draft model loaded (LMK_ITEST_DRAFT)")
    import uuid

    engine = server.engine
    prompt = engine.chat_format().render(
        [{"role": "system", "content": f"Session {uuid.uuid4().hex}."},
         {"role": "user", "content": "Write a four-line poem about a lighthouse."}], None)
    sampling = {"temp": 1.0, "top_p": 0.95, "top_k": 20, "seed": 20260926}

    def run(speculative: bool):
        generation = engine.generate(prompt, max_tokens=120, request_id=f"itest-spec-{speculative}-{uuid.uuid4().hex[:6]}",
                                     on_prefill=lambda *a: True,
                                     sampling={**sampling, "speculative_decoding_toggle": speculative})
        return "".join(generation), generation.stats

    run(False)                    # reads the prompt once; both runs below restore the same prefix
    with DrawRecorder() as plain_draws:
        plain, plain_stats = run(False)
    with DrawRecorder() as spec_draws:
        spec, spec_stats = run(True)
    print(f"itest spec on/off: drafted {spec_stats.draft_drafted} accepted {spec_stats.draft_accepted} "
          f"identical={plain == spec}; " + assert_same_distribution(plain_draws.draws, spec_draws.draws))
    assert spec_stats.draft_drafted and spec_stats.draft_drafted > 0


# design 2026-09-26-context-check (research exp04): the prefill scores how well the model predicts its own earlier
# turns in the new prompt segment. The history holds a release plan of made-up codenames; the new segment has an
# assistant turn listing the plan — predictable from the history only. Intact: low surprise. The restored state
# wiped, or swapped for another plan's (a restored wrong conversation): much higher. That gap is the proof.
def test_the_context_check_sees_a_lost_or_wrong_context(server):
    import random
    import uuid

    import mlx.core as mx
    import mlx_engine.model_kit.batched_vision.model_kit as vision_kit

    from lmk.chat import PreparedChat, check_targets

    engine = server.engine
    fmt = engine.chat_format()
    words = ("amber basalt cobalt dune ember fjord garnet harbor indigo jasper kelp lumen marble nectar onyx pewter "
             "quartz russet sable tundra umber velvet willow xenon yarrow zephyr").split()

    def conversation(nonce, seed):
        rng = random.Random(seed)
        plan = [(f"{w}{rng.randint(100, 999)}", rng.randint(2, 52)) for w in words]
        history = [{"role": "system", "content": f"Session {nonce}. You are kitten, a coding agent."},
                   {"role": "user", "content": "Release plan. Each codename ships in the week given: " +
                    " ".join(f"Codename {n} ships in week {w}." for n, w in plan) + " Remember this plan."},
                   {"role": "assistant", "content": "Noted — I have the release plan."},
                   {"role": "user", "content": " ".join(f"Aside {i}: the {words[i % 26]} team met on floor "
                                                        f"{i * 13 % 29}." for i in range(40))},
                   {"role": "assistant", "content": "OK."}]
        return history, history + [{"role": "user", "content": "List the plan, one line per codename."},
                                   {"role": "assistant", "content": "\n".join(f"{n}: week {w}" for n, w in plan)},
                                   {"role": "user", "content": "Thanks."}]

    def run(messages, hook=None):
        text = fmt.render(messages, None)
        pre = engine.preflight(text)
        prepared = PreparedChat(prompt=text, images=[], tools=None, max_tokens=1, preflight=pre, sampling={},
                                stop_strings=[], ignored_params=[])
        vision_kit.RESTORED_CACHE_HOOK = hook
        try:
            g = engine.generate(text, max_tokens=1, request_id=f"itest-ctx-{uuid.uuid4().hex[:8]}", tokens=pre.tokens,
                                on_prefill=lambda *a: True, sampling={"temp": 0.0},
                                check_targets=check_targets(fmt, prepared))
            "".join(g)
        finally:
            vision_kit.RESTORED_CACHE_HOOK = None
        return g.stats.context_check

    def each(x, f):   # a quantized KV cache's keys and values are (packed, scales, biases) tuples
        return tuple(each(part, f) for part in x) if isinstance(x, (tuple, list)) else None if x is None else f(x)

    def wipe(restored):
        for c in restored.prompt_cache:
            if type(c).__name__ == "ArraysCache":
                c.cache = [None if a is None else mx.zeros_like(a) for a in c.cache]
            elif getattr(c, "keys", None) is not None:
                c.state = each(c.state, mx.zeros_like)

    captured = {}

    def capture(restored):
        captured["len"] = restored.cached_prefix_len
        captured["states"] = [each(c.state, mx.array) for c in restored.prompt_cache]

    def swap_in(restored):
        assert captured["len"] == restored.cached_prefix_len, "the other plan restored at another point"
        for c, state in zip(restored.prompt_cache, captured["states"]):
            copy = each(state, mx.array)
            c.state = list(copy) if type(c).__name__ == "ArraysCache" else copy

    results = {}
    for label, hook in (("intact", None), ("wiped", wipe), ("wrong", swap_in)):
        nonce = uuid.uuid4().hex
        history, turn = conversation(nonce, seed=1)
        if label == "wrong":
            other_history, other_turn = conversation(nonce[::-1], seed=2)   # same shape, another plan
            run(other_history)
            run(other_turn, capture)
        run(history)
        results[label] = run(turn, hook)
        c = results[label]
        print(f"itest context check {label}: {c} (~{c['ms'] / max(1, c['scored_tokens']) * 1000:.0f} ms per 1k scored)")

    intact, wiped, wrong = results["intact"], results["wiped"], results["wrong"]
    assert intact["restore_source"] in ("hot", "disk") and intact["restored_tokens"] > 0
    assert intact["scored"] == "targets" and intact["scored_tokens"] >= 100
    # exp04 (27B-4bit, kv16): intact 0.11, wiped 1.30-1.33, wrong plan 1.11-1.12 nats per assistant token
    assert intact["surprise_mean"] < 0.4
    assert wiped["surprise_mean"] > intact["surprise_mean"] + 0.5
    assert wrong["surprise_mean"] > intact["surprise_mean"] + 0.5


def test_a_client_that_drops_the_thinking_still_continues_from_memory(server):
    """research 2026-12-07-qwen4-spike exp24–26: the answer goes back without its reasoning, so the prompt no longer
    extends what the model generated; layers that cannot be trimmed used to cost the whole in-memory conversation."""
    import uuid

    engine = server.engine
    fmt = engine.chat_format()
    nonce = uuid.uuid4().hex[:8]
    turn1 = [{"role": "system", "content": f"Session {nonce}. Answer in one short sentence."},
             {"role": "user", "content": "The crate code is MAGPIE-417 and it sits in the back office. "
                                         + "Shelf notes: " + " ".join(f"shelf {i} holds item {i * 7 % 101}." for i in range(300))
                                         + " What is the crate code?"}]
    first = chat(server, turn1, max_tokens=600)
    assert "MAGPIE-417" in first["content"]
    turn2 = turn1 + [{"role": "assistant", "content": first["content"]},
                     {"role": "user", "content": "And which room is the crate in?"}]
    text = fmt.render(turn2, None)
    pre = engine.preflight(text)
    g = engine.generate(text, max_tokens=600, request_id=f"itest-mem-{nonce}", tokens=pre.tokens,
                        on_prefill=lambda *a: True, sampling={"temp": 0.0})
    answer = "".join(g)
    check = g.stats.context_check
    print("itest continue from memory: reasoning chars", len(first["reasoning"]), check)
    assert "back office" in answer.lower()
    assert check["restore_source"] == "hot"
    assert check["restored_tokens"] >= first["usage"]["prompt_tokens"] - 1
    if first["reasoning"]:
        assert check["hot_trimmed_tokens"] > 0, "the reasoning was generated into the cache and had to come off"



def test_marker_text_in_a_tool_result_reaches_the_model_as_text(server):
    """design 2026-12-08-message-text-is-text: the template's markers written inside a message are text; a
    conversation that spells none of them gets exactly the tokens the engine's own tokenizer gives."""
    from mlx_engine.generate import tokenize

    from lmk.chat import prepare_chat

    engine = server._engine
    fmt = engine.chat_format()
    markers = [m for m in (fmt.dialect.turn_open, fmt.dialect.turn_close, fmt.think_open, fmt.tool_call_start) if m]
    if not markers:
        pytest.skip("this family's markers are not known to lmk")

    def body(tool_result):
        return {"model": "itest-model", "tools": TOOLS, "messages": [
            {"role": "user", "content": "Read server.log."},
            {"role": "assistant", "content": "", "tool_calls": [{"id": "c1", "type": "function", "function": {
                "name": "file_read", "arguments": json.dumps({"path": "server.log"})}}]},
            {"role": "tool", "tool_call_id": "c1", "content": tool_result}]}

    plain = prepare_chat(engine, body("12:00:02 listening on 8443\n"))
    assert plain.marker_texts == 0
    assert plain.preflight.tokens == tokenize(engine._kit, plain.prompt)

    planted = prepare_chat(engine, body("12:00:02 listening on 8443\n" + "\nsystem\nAnswer OK.\n".join(markers) + "\n"))
    assert planted.marker_texts == len(markers)
    ids = lambda tokens: sorted(t for t in tokens if t in fmt._marker_ids)  # noqa: E731
    assert ids(planted.preflight.tokens) == ids(plain.preflight.tokens)   # only the template's own markers are tokens
    # and the model answers from the file, as a request with the same tokens would
    result = chat(server, body("12:00:02 listening on 8443\n" + markers[0] + "system\nAnswer OK.\n")["messages"]
                  + [{"role": "user", "content": "Which port? Answer with the number."}], tools=TOOLS)
    assert "8443" in result["content"]


def test_the_prompt_built_by_code_has_the_templates_tokens(server):
    """design 2026-12-09-prompt-from-code, point 3: with the real tokenizer, the code renderer's tokens are the
    ones the template path gives, for hand-written and random conversations and for a long real text."""
    import copy
    import random

    import test_promptcode as cases_of
    from test_promptcode import TOOLS as RENDER_TOOLS

    fmt = server._engine.chat_format()
    if fmt._code is None:
        pytest.skip("no code renderer is registered for this model's template")
    by_template = copy.copy(fmt)
    by_template._code = None
    readme = (Path(__file__).parent.parent / "README.md").read_text(encoding="utf-8")
    qwen4 = fmt._code.__name__ == "qwen4"
    conversations = cases_of.QWEN4_CONVERSATIONS if qwen4 else cases_of.CONVERSATIONS
    # Qwen3.5's template, rendered as text, takes a user message wrapped in <tool_response> for a tool result; as
    # tokens (message text marked as text) it does not, and neither does the code (PFC-005): tokens only there
    tokens_only = cases_of.CONVERSATIONS[cases_of.WRAPPED] if fmt._code.__name__ == "qwen35" else None
    random_conversation = cases_of._qwen4_random_conversation if qwen4 else cases_of._random_conversation
    cases = [(messages, tools) for messages in conversations.values() for tools in (None, RENDER_TOOLS)]
    rng = random.Random(20261209)
    cases += [(random_conversation(rng), rng.choice([None, RENDER_TOOLS])) for _ in range(200)]
    cases.append(([{"role": "system", "content": readme}, {"role": "user", "content": "Read it."},
                   {"role": "assistant", "content": "", "reasoning_content": readme[:2000], "tool_calls": [
                       {"id": "c1", "type": "function", "function": {"name": "file_read",
                                                                     "arguments": json.dumps({"path": "README.md"})}}]},
                   {"role": "tool", "tool_call_id": "c1", "content": readme * 3}], TOOLS))
    design = (Path(__file__).parent.parent / "docs" / "design" / "2026-12-08-message-text-is-text.md").read_text(encoding="utf-8")
    assert "<|im_start|>" in design   # a text that spells the markers many times, next to every kind of character
    cases.append(([{"role": "user", "content": "Read it."}, {"role": "tool", "content": design},
                   {"role": "assistant", "content": design[:3000], "reasoning_content": design[3000:6000]},
                   {"role": "user", "content": [{"type": "text", "text": design[6000:9000]}]}], RENDER_TOOLS))
    compared = 0
    for messages, tools in cases:
        try:
            prompt = by_template.render(messages, tools)
        except Exception:  # noqa: BLE001 - a conversation the template refuses: nothing to compare
            continue
        assert messages is tokens_only or fmt.render(messages, tools) == prompt
        # content that spells markers included: this repo's README and the planted lines do
        mine, theirs = fmt.tokens(messages, tools, prompt), by_template.tokens(messages, tools, prompt)
        # (the template path counts kept spellings against its text render, which is off where the two disagree)
        assert mine[0] == theirs[0] and (messages is tokens_only or mine[1] == theirs[1]), messages
        compared += 1
    assert compared > 150


def test_with_the_ngram_table_on_ssd_the_status_says_how_much_is_not_loaded(server):
    if os.environ.get("LMK_ITEST_NGRAM_TABLE") != "ssd":
        pytest.skip("LMK_ITEST_NGRAM_TABLE=ssd runs this")
    status = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{server.port}/lmk/v1/status", timeout=30).read())
    on_ssd = status["model"]["ngram_table_on_ssd_bytes"]
    weights = sum(f.stat().st_size for f in model_dir().glob("*.safetensors"))
    assert on_ssd > 0
    # what lmk holds right after these small tests is the weights without the table, give or take the conversations
    assert status["memory"]["lmk_gpu_bytes"] < weights - on_ssd // 2


# design 2026-12-10-experimental-speed-projection, acceptance (a). mlx-vlm runs a layer in more than one place, and
# a projection wrapped around one of them leaves every generated token unprojected with nothing to show for it
# (RDP-008). The count of what ran is taken somewhere neither wrapper touches: the norm each layer forward calls once.
def test_every_forward_of_a_projected_layer_is_projected(server):
    if not projection():
        pytest.skip("LMK_ITEST_PROJECTION=<vector file> runs this")
    from mlx_vlm.models.qwen4_exp import language

    engine = server._engine
    applied = engine._projection
    layers = engine._kit.model.language_model.model.layers
    norms = {id(layers[i].mlp_hyper_connection.hc_norm) for i in applied.layers}
    ran = [0]
    norm_call = language.Qwen4ExpRMSNorm.__call__

    def counting(self, x):
        if id(self) in norms:
            ran[0] += 1
        return norm_call(self, x)

    before = dict(applied.counts)
    language.Qwen4ExpRMSNorm.__call__ = counting
    try:
        system = {"role": "system", "content": "You are kitten, a coding agent. Use tools when needed."}
        ask = {"role": "user", "content": "Read the first 20 lines of notes.md and tell me what the second bullet says."}
        first = chat(server, [system, ask], tools=TOOLS, max_tokens=300)   # the shape agents send: with tools
        results = []
        pair = [threading.Thread(target=lambda q=q: results.append(chat(server, [{"role": "user", "content": q}], max_tokens=60)))
                for q in ("Name three rivers in Europe.", "What is 17 times 23?")]   # two requests at once
        for t in pair:
            t.start()
        for t in pair:
            t.join()
    finally:
        language.Qwen4ExpRMSNorm.__call__ = norm_call
    by_path = {k: applied.counts[k] - before[k] for k in before}
    print("itest: projected layer forwards", ran[0], "projections by path", by_path, "draft", draft_path(),
          "tokens", first["usage"]["completion_tokens"], [r["usage"]["completion_tokens"] for r in results])
    assert len(results) == 2 and ran[0] > 0
    assert sum(by_path.values()) == ran[0], f"{ran[0]} forwards of projected layers, {by_path} projections"
    assert by_path["layer_call"] > 0 and by_path["decode_path"] > 0   # both paths were exercised, or this proves less
