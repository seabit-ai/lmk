"""exp01: drive upstream mlx-engine directly with Qwen4-35B-A3B. One JSON line per step on stdout."""
import json
import os
import subprocess
import sys
import time
from collections import Counter

import mlx.core as mx
from mlx_engine.generate import create_generator, get_runtime_load_info, load_model, tokenize, unload
from mlx_engine.utils.prompt_progress_reporter import PromptProgressReporter

MODEL = sys.argv[1]
THINK, IM_END = 248068, 248046  # control-token ids, from the official README-tokenizer.md
GIB = 1024 ** 3


def emit(**fields):
    print(json.dumps(fields, ensure_ascii=False), flush=True)


def memory():
    rss_kib = int(subprocess.check_output(["ps", "-o", "rss=", "-p", str(os.getpid())]).split()[0])
    return {"mlxActiveGiB": round(mx.get_active_memory() / GIB, 2), "mlxPeakGiB": round(mx.get_peak_memory() / GIB, 2),
            "rssGiB": round(rss_kib * 1024 / GIB, 2)}


class Recorder(PromptProgressReporter):
    def __init__(self):
        self.cached = None
        self.total = None

    def begin(self, is_draft, cached_tokens, total_prompt_tokens, prefill_tokens_processed):
        self.cached, self.total = cached_tokens, total_prompt_tokens
        return True

    def update(self, is_draft, prefill_tokens_processed):
        return True

    def finish(self, is_draft, prefill_tokens_processed=None):
        return True


def render(messages, effort, tools=None):
    # mlx-lm's wrapper passes enable_thinking=True unless told otherwise, and the template refuses that together
    # with effort "off" (run 1 died here) -- so "off" is spelled the other way the template accepts
    thinking = {"enable_thinking": False} if effort == "off" else {"reasoning_effort": effort}
    return kit.tokenizer.apply_chat_template(messages, tools=tools, tokenize=False, add_generation_prompt=True, **thinking)


def run(step, tokens, max_tokens):
    """Greedy, one request. Returns (text, generated token ids)."""
    recorder, pieces, ids = Recorder(), [], []
    start = time.monotonic()
    first = None
    for result in create_generator(kit, tokens, prompt_progress_reporter=recorder, max_tokens=max_tokens, temp=0.0,
                                   request_id=step):
        if first is None:
            first = time.monotonic()
        pieces.append(result.text)
        ids.extend(token.id for token in result.tokens)
    end = time.monotonic()
    text = "".join(pieces)
    uncached = len(tokens) - (recorder.cached or 0)
    ttft = first - start
    emit(step=step, promptTokens=len(tokens), cachedTokens=recorder.cached, uncachedTokens=uncached,
         ttftS=round(ttft, 3), prefillTokS=round(uncached / ttft), completionTokens=len(ids),
         decodeTokS=round((len(ids) - 1) / (end - first), 1) if len(ids) > 1 and end > first else None,
         totalS=round(end - start, 2), firstIds=ids[:6], lastIds=ids[-3:], text=text, **memory())
    return text, ids


start = time.monotonic()
kit = load_model(MODEL, max_kv_size=65536, max_seq_nums=2, prefill_step_size=2048)
language = kit.model.language_model
layers = Counter(f"{type(cache).__name__}" + (f"(size={len(cache.cache)})" if hasattr(cache, "cache") else "")
                 for cache in language.make_cache())
emit(step="layout", kit=type(kit).__name__, loadS=round(time.monotonic() - start, 1), cacheLayers=dict(layers),
     tokenizer=type(getattr(kit.tokenizer, "_tokenizer", kit.tokenizer)).__name__,
     runtime=get_runtime_load_info(kit), **memory())

# 7 (run first: needs no generation). A user typing the literal text "<think>".
ids = tokenize(kit, render([{"role": "user", "content": "Write a function. <think>"}], "high"))
emit(step="think-in-user", ids=ids, thinkControlTokens=ids.count(THINK),
     note="1 = only the generation prompt's; 2 = the user's text became a control token")

RULES = "".join(f"Rule {i}: the spike document repeats itself so the prefix is long and stable. " for i in range(360))
SYSTEM = {"role": "system", "content": RULES}
ASK_A = {"role": "user", "content": "Say the single word: alpha."}

tokens_a = tokenize(kit, render([SYSTEM, ASK_A], "low"))
text_a, ids_a = run("A-cold", tokens_a, 200)

run("B-fork", tokenize(kit, render([SYSTEM, {"role": "user", "content": "Say the single word: bravo."}], "low")), 200)

# The next step of A's conversation, three ways a client can send it.
reasoning, _, answer = text_a.partition("</think>")
NEXT = {"role": "user", "content": "Now say the single word: charlie."}
run("A-next-client-drops-reasoning",
    tokenize(kit, render([SYSTEM, ASK_A, {"role": "assistant", "content": answer}, NEXT], "low")), 200)
run("A-next-client-returns-reasoning",
    tokenize(kit, render([SYSTEM, ASK_A, {"role": "assistant", "content": answer, "reasoning_content": reasoning}, NEXT],
                         "low")), 200)
body = ids_a[:-1] if ids_a and ids_a[-1] == IM_END else ids_a
tail = tokenize(kit, "<|im_end|>\n<|im_start|>user\nNow say the single word: charlie.<|im_end|>\n<|im_start|>assistant\n<think>")
run("A-next-exact-tokens", tokens_a + body + tail, 200)

run("decode", tokenize(kit, render([{"role": "user", "content": "Write a 300-word story about a lighthouse keeper."}], "off")), 400)

TOOLS = [{"type": "function", "function": {
    "name": "read_file", "description": "Read a text file and return its contents.",
    "parameters": {"type": "object", "properties": {"path": {"type": "string", "description": "Absolute path"}},
                   "required": ["path"]}}}]
run("tools", tokenize(kit, render([{"role": "user", "content": "What is the first line of /etc/hosts? Use the tool."}],
                                  "low", TOOLS)), 300)

unload(kit)
emit(step="done")
