"""exp09: one-piece prefill with a small nudge on the embeddings, against a clean one-piece run. mlx-vlm only."""
import json
import sys

import mlx.core as mx
from mlx_vlm import load

model, processor = load(sys.argv[1])
tokenizer = processor.tokenizer
language = model.language_model
inner = language.model
LAYERS = list(range(len(inner.layers)))

system = "".join(f"Rule {i}: the spike document repeats itself so the prefix is long and stable. " for i in range(360))
text = tokenizer.apply_chat_template(
    [{"role": "system", "content": system}, {"role": "user", "content": "Say the single word: alpha."}],
    tokenize=False, add_generation_prompt=True, reasoning_effort="low")
ids = mx.array([tokenizer.encode(text, add_special_tokens=False)])
clean = inner.embed_tokens(ids).astype(mx.float32)
mx.eval(clean)


def run(embeds):
    sink = []
    final = inner(ids, inputs_embeds=embeds, cache=language.make_cache(), capture_layer_ids=LAYERS, hidden_sink=sink)
    states = [layer[0, -1].astype(mx.float32) for layer in sink] + [final[0, -1].astype(mx.float32)]
    logits = language.lm_head(states[-1][None, None])[0, 0].astype(mx.float32)
    mx.eval(states, logits)
    return states, logits


def rel(a, b):
    return float(mx.linalg.norm(a - b) / mx.linalg.norm(b))


ref, ref_logits = run(clean)
ref_probs = mx.softmax(ref_logits)
mx.random.seed(0)
nudges = []
for scale in (1e-6, 1e-5, 1e-3):
    noise = mx.random.normal(clean.shape)
    nudges.append((f"noise {scale:g}", clean + noise * (scale * mx.linalg.norm(clean) / mx.linalg.norm(noise))))
nudges.append(("bf16 round-trip", clean.astype(mx.bfloat16).astype(mx.float32)))
for label, embeds in nudges:
    states, logits = run(embeds)
    probs = mx.softmax(logits)
    by_layer = [rel(s, r) for s, r in zip(states[:-1], ref[:-1])]
    print(json.dumps({
        "nudge": label, "inputRel": rel(embeds, clean),
        "relL2ByLayer": [float(f"{x:.3g}") for x in by_layer], "relL2Final": float(f"{rel(states[-1], ref[-1]):.3g}"),
        "tvFullVocab": round(float(0.5 * mx.abs(probs - ref_probs).sum()), 6),
        "top": tokenizer.decode([int(mx.argmax(logits))]), "pTop": round(float(probs.max()), 4),
        "topRef": tokenizer.decode([int(mx.argmax(ref_logits))]), "pTopRef": round(float(ref_probs.max()), 4),
    }), flush=True)
