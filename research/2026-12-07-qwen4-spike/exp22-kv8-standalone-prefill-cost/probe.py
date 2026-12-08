"""exp22: prefill / decode speed and cache size of Qwen4 with a float or an 8-bit KV cache, mlx-vlm's own loop.
usage: probe.py <model dir> <kv16|kv8> <prompt tokens, about>; one JSON line on stdout."""
import json
import sys
import time

import mlx.core as mx
from mlx_vlm import load
from mlx_vlm.generate import stream_generate
from mlx_vlm.models.cache import make_prompt_cache

MODEL, ARM, TARGET = sys.argv[1], sys.argv[2], int(sys.argv[3])
FILLER = ("The harbour office keeps a ledger of every vessel that ties up at the north quay: its name, its flag, the "
          "tonnage declared, the cargo, the berth and the hour. Entry {n} records the coaster {name}, {tons} tons, "
          "carrying {cargo}, berth {berth}, cleared at {hour}:00.\n")
NAMES, CARGO = ["Marigold", "Ostrea", "Halcyon", "Brisa", "Kestrel", "Tern", "Wend"], ["salt", "timber", "barley", "slate", "wool", "tin"]

model, processor = load(MODEL)
tokenizer = getattr(processor, "tokenizer", processor)
lines, n = [], 0
per_line = len(tokenizer.encode(FILLER.format(n=1000, name="Marigold", tons=412, cargo="timber", berth=7, hour=14)))
while n * per_line < TARGET:
    n += 1
    lines.append(FILLER.format(n=n, name=NAMES[n % 7], tons=200 + (n * 37) % 600, cargo=CARGO[n % 6], berth=1 + n % 9, hour=n % 24))
ask = n // 2
question = f"\nWhich coaster does entry {ask} record, and what was it carrying? Answer in one sentence."
prompt = tokenizer.apply_chat_template([{"role": "user", "content": "".join(lines) + question}], tokenize=False,
                                       add_generation_prompt=True, enable_thinking=False)
kwargs = dict(max_tokens=64, temperature=0.0)
if ARM == "kv8":
    kwargs.update(kv_bits=8, quantized_kv_start=0)
cache = make_prompt_cache(model.language_model)
kwargs["prompt_cache"] = cache

mx.reset_peak_memory()
start, first_at, ids, text, last = time.monotonic(), None, [], [], None
for result in stream_generate(model, processor, prompt, **kwargs):
    if first_at is None:
        first_at = time.monotonic()
    if result.token is not None:
        ids.append(int(result.token))
    text.append(result.text)
    last = result
end = time.monotonic()
by_class = {}
for entry in cache:
    name = type(entry).__name__
    by_class[name] = by_class.get(name, 0) + int(getattr(entry, "nbytes", 0) or 0)
print(json.dumps({"arm": ARM, "promptTokens": last.prompt_tokens, "firstTokenS": round(first_at - start, 2),
                  "prefillTokS": round(last.prompt_tokens / (first_at - start), 1), "mlxVlmPromptTps": round(last.prompt_tps, 1),
                  "decodeTokS": round((len(ids) - 1) / (end - first_at), 1), "tokens": len(ids),
                  "peakGiB": round(mx.get_peak_memory() / 2**30, 2), "activeGiB": round(mx.get_active_memory() / 2**30, 2),
                  "cacheBytesByClass": by_class, "cacheBytesPerToken": round(sum(by_class.values()) / last.prompt_tokens),
                  "expected": f"entry {ask}: {NAMES[ask % 7]}, {CARGO[ask % 6]}", "ids": ids, "text": "".join(text)}, ensure_ascii=False), flush=True)
