"""exp05: the first generated token's top log-probabilities, for one model at one prefill chunk."""
import json
import sys

from mlx_engine.generate import create_generator, load_model, tokenize, unload

MODEL, CHUNK = sys.argv[1], int(sys.argv[2])
kit = load_model(MODEL, max_kv_size=65536, max_seq_nums=2, prefill_step_size=CHUNK, enable_disk_cache=False)
for rules in (80, 360):
    system = "".join(f"Rule {i}: the spike document repeats itself so the prefix is long and stable. " for i in range(rules))
    text = kit.tokenizer.apply_chat_template(
        [{"role": "system", "content": system}, {"role": "user", "content": "Say the single word: alpha."}],
        tokenize=False, add_generation_prompt=True, reasoning_effort="low")
    tokens = tokenize(kit, text)
    top = []
    for result in create_generator(kit, tokens, max_tokens=1, temp=0.0, top_logprobs=10, request_id=f"r{rules}"):
        for candidates in result.top_logprobs:
            top = top or [{"id": t.id, "text": t.text, "logprob": t.logprob} for t in candidates]
    print(json.dumps({"chunk": CHUNK, "rules": rules, "promptTokens": len(tokens), "top": top}, ensure_ascii=False), flush=True)
unload(kit)
