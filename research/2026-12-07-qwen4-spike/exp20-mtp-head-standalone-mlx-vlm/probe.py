"""exp20: decode speed and draft acceptance of Qwen4 with and without its MTP head, in mlx-vlm's own loop.
usage: probe.py <model dir> <head dir or -> <block size or 0> ; one JSON line per generation on stdout."""
import json
import sys
import time

import mlx.core as mx
from mlx_vlm import load
from mlx_vlm.generate import stream_generate
from mlx_vlm.speculative.drafters import load_drafter
from mlx_vlm.speculative.drafters.qwen4_exp_mtp.qwen4_exp_mtp import Qwen4ExpMTPDraftModel

MODEL, HEAD, BLOCK = sys.argv[1], sys.argv[2], int(sys.argv[3])
NEW_TOKENS = 400
CALC = "def amount(hours, rate):\n    total = 0\n    for h in hours:\n        total += h * rate\n    return round(total, 2)\n"
PROMPTS = {
    "prose": [{"role": "user", "content": "Write a 250-word story about a lighthouse keeper."}],
    "code": [{"role": "user", "content": "Write a Python class implementing an LRU cache with get and put, with type hints and docstrings."}],
    "tools": [{"role": "user", "content": "Read calc.py, then rewrite amount() with a generator expression, type hints and a docstring, and explain the change."},
              {"role": "assistant", "content": "", "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "file_read", "arguments": {"path": "calc.py"}}}]},
              {"role": "tool", "tool_call_id": "c1", "content": CALC}],
}
TOOLS = [{"type": "function", "function": {"name": "file_read", "description": "Read a text file.",
                                           "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}}]

# mlx-vlm 0.8.3 refuses a target whose model_type does not start with "qwen4_exp"; the released weights say
# "qwen4_moe_text" (same classes). Keep the hc_count half of the check.
def _compatible(self, target_model):
    target = getattr(target_model, "language_model", target_model)
    assert target.args.hc_count == self.args.hc_count
Qwen4ExpMTPDraftModel.validate_target_compatibility = _compatible

model, processor = load(MODEL)
draft, kind = (None, None) if HEAD == "-" else load_drafter(HEAD)
tokenizer = getattr(processor, "tokenizer", processor)


def run(name, sampling, record=True):
    messages = PROMPTS[name]
    prompt = tokenizer.apply_chat_template(messages, tools=TOOLS if name == "tools" else None, tokenize=False,
                                           add_generation_prompt=True, enable_thinking=False)
    kwargs = dict(max_tokens=NEW_TOKENS, temperature=0.0) if sampling == "greedy" else \
        dict(max_tokens=NEW_TOKENS, temperature=1.0, top_p=0.95, top_k=20, seed=20261208)
    if draft is not None:
        kwargs.update(draft_model=draft, draft_kind=kind)
        if BLOCK:
            kwargs["draft_block_size"] = BLOCK
    ids, text, last, first_at = [], [], None, None
    start = time.monotonic()
    for result in stream_generate(model, processor, prompt, **kwargs):
        if first_at is None:
            first_at = time.monotonic()
        if result.token is not None:
            ids.append(int(result.token))
        text.append(result.text)
        last = result
    end = time.monotonic()
    if not record:
        return
    n = last.generation_tokens
    accept, drafted = (sum(getattr(draft, "accept_lens", [])), sum(getattr(draft, "draft_lens", []))) if draft is not None else (None, None)
    print(json.dumps({"prompt": name, "sampling": sampling, "head": HEAD.rstrip("/").split("/")[-1], "block": BLOCK,
                      "promptTokens": last.prompt_tokens, "tokens": n, "seconds": round(end - start, 3),
                      "decodeTokS": round((n - 1) / (end - first_at), 1) if n > 1 else None, "mlxVlmTps": round(last.generation_tps, 1),
                      "rounds": len(getattr(draft, "accept_lens", [])) if draft is not None else None,
                      "accepted": accept, "drafted": drafted,
                      "speculativeStats": {k: getattr(draft, k) for k in ("speculative_total_accepted", "speculative_total_drafted", "speculative_rounds") if hasattr(draft, k)} if draft is not None else None,
                      "peakGiB": round(mx.get_peak_memory() / 2**30, 1), "first50": ids[:50], "text": "".join(text)}, ensure_ascii=False), flush=True)


run("prose", "greedy", record=False)
for sampling in ("greedy", "sampled"):
    for name in PROMPTS:
        run(name, sampling)
