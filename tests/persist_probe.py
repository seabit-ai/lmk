"""One process = one life of the server. Loads the model with a persistent
cache directory, prefills one fixed prompt, prints what the cache gave it."""
import json
import os
import sys
from pathlib import Path

from lmk.engine import MlxEngine

model_dir, cache_dir = Path(sys.argv[1]), Path(sys.argv[2])
table = {}
if os.environ.get("LMK_ITEST_NGRAM_TABLE") == "ssd":
    from lmk.ngramtable import table_bytes
    table = {"ngram_table_view": cache_dir.parent / f"model-view-{os.getpid()}", "ngram_table_on_ssd_bytes": table_bytes(model_dir)}
engine = MlxEngine("probe", model_dir, 32768, cache_dir=cache_dir,
                   kv_cache_bits=int(os.environ.get("LMK_ITEST_KV_BITS") or 16), **table)
messages = [{"role": "system", "content": "".join(f"Persist rule {i}: one short sentence only. " for i in range(250))},
            {"role": "user", "content": "Say hello."}]
prompt = engine.chat_format().render(messages, None)
gen = engine.generate(prompt, max_tokens=24, request_id="persist-probe", on_prefill=lambda *_: True,
                      sampling={"temp": 0.0})
text = "".join(gen)
engine.close()
print("PROBE " + json.dumps({"prompt_tokens": gen.stats.prompt_tokens, "cached_tokens": gen.stats.cached_tokens,
                             "text": text}))
