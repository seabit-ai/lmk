"""exp08 (float32 activations): per-layer hidden state at the last prompt position, one piece against chunked. mlx-vlm only."""
import json
import sys

import mlx.core as mx
from mlx_vlm import load

model, processor = load(sys.argv[1])
tokenizer = processor.tokenizer
language = model.language_model
inner = language.model
DTYPES = set()
LAYERS = list(range(len(inner.layers)))


def prompt_ids(rules):
    system = "".join(f"Rule {i}: the spike document repeats itself so the prefix is long and stable. " for i in range(rules))
    text = tokenizer.apply_chat_template(
        [{"role": "system", "content": system}, {"role": "user", "content": "Say the single word: alpha."}],
        tokenize=False, add_generation_prompt=True, reasoning_effort="low")
    return tokenizer.encode(text, add_special_tokens=False)


def last_position_states(ids, chunk):
    cache = language.make_cache()
    states = None
    for start in range(0, len(ids), chunk):
        sink = []
        piece = mx.array([ids[start:start + chunk]])
        final = inner(piece, inputs_embeds=inner.embed_tokens(piece).astype(mx.float32), cache=cache,
                      capture_layer_ids=LAYERS, hidden_sink=sink)
        DTYPES.add(str(sink[0].dtype))
        states = [layer[0, -1].astype(mx.float32) for layer in sink] + [final[0, -1].astype(mx.float32)]
        mx.eval(states, [c.state for c in cache])
    logits = language.lm_head(states[-1][None, None])[0, 0].astype(mx.float32)
    mx.eval(logits)
    return states, logits


def rel(a, b):
    return float(mx.linalg.norm(a - b) / mx.linalg.norm(b))


for rules in (360,):
    ids = prompt_ids(rules)
    ref, ref_logits = last_position_states(ids, len(ids))
    ref_probs = mx.softmax(ref_logits)
    for label, chunk in (("one-piece-again", len(ids)), ("2048", 2048), ("512", 512)):
        states, logits = last_position_states(ids, chunk)
        probs = mx.softmax(logits)
        print(json.dumps({
            "promptTokens": len(ids), "cut": label, "layer0Dtype": sorted(DTYPES),
            "relL2ByLayer": [round(rel(s, r), 6) for s, r in zip(states[:-1], ref[:-1])],
            "relL2Final": round(rel(states[-1], ref[-1]), 6),
            "tvFullVocab": round(float(0.5 * mx.abs(probs - ref_probs).sum()), 6),
            "top": tokenizer.decode([int(mx.argmax(logits))]), "topRef": tokenizer.decode([int(mx.argmax(ref_logits))]),
        }), flush=True)
