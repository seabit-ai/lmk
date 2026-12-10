"""Table on SSD as stored, then the same model with the table's rows replaced by zeros. usage: ablate.py <model dir>"""
import sys, tempfile
from pathlib import Path
import mlx.core as mx
from lmk import ngramtable
from mlx_vlm import load, generate
from mlx_vlm.models.qwen4_exp import ple_storage

model_dir = Path(sys.argv[1])
view = ngramtable.make_view(model_dir, Path(tempfile.mkdtemp()) / "view")
model, processor = load(str(view))
tok = getattr(processor, "tokenizer", processor)
prompt = tok.apply_chat_template([{"role": "user", "content": "What is the capital of France? Answer in one short sentence."}],
                                 tokenize=False, add_generation_prompt=True, enable_thinking=False)
def run(label):
    out = generate(model, processor, prompt, max_tokens=24, temperature=0.0, verbose=False)
    print(label, repr(getattr(out, "text", out))[:300], flush=True)
run("table as stored:")
real = ple_storage.QuantizedMMapNGramEmbedding.__call__
ple_storage.QuantizedMMapNGramEmbedding.__call__ = lambda self, ids: mx.zeros_like(real(self, ids))
run("table zeroed:   ")
