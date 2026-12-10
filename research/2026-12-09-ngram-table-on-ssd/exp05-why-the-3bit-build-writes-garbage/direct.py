"""Flash-Next through mlx-vlm alone (no lmk server, no engine): table on SSD via lmk's view."""
import sys, tempfile, time
from pathlib import Path
import mlx.core as mx
from lmk import ngramtable
from mlx_vlm import load, generate
from mlx_vlm.prompt_utils import apply_chat_template

model_dir = Path(sys.argv[1])
view = ngramtable.make_view(model_dir, Path(tempfile.mkdtemp()) / "view")
t = time.time(); model, processor = load(str(view)); print("loaded", round(time.time() - t), "s", round(mx.get_active_memory() / 2**30, 1), "GiB", flush=True)
tok = getattr(processor, "tokenizer", processor)
for q in ("What is the capital of France? One word.", "Write a Python function that adds two numbers."):
    prompt = tok.apply_chat_template([{"role": "user", "content": q}], tokenize=False, add_generation_prompt=True, enable_thinking=False)
    out = generate(model, processor, prompt, max_tokens=48, temperature=0.0, verbose=False)
    print("PROMPT TAIL", repr(prompt[-60:])); print("OUT", repr(getattr(out, "text", out))[:400], flush=True)
ids = tok.encode("Hello world, this is a test.")
print("ids", ids[:12])
