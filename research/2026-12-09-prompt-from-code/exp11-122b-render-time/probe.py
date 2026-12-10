"""exp11: exp05 on Qwen3.5 122B's tokenizer, thinking off: time to build the prompt (render + tokens), code path against template path, tokenizer only."""
import copy
import glob
import json
import os
import statistics
import time
from pathlib import Path

from mlx_lm.tokenizer_utils import load

from lmk.chatformat import TemplateChatFormat

REPO = Path(__file__).resolve().parents[3]
PATH = Path(sorted(glob.glob(os.path.expanduser(
    "~/.cache/huggingface/hub/models--mlx-community--Qwen3.5-122B-A10B-4bit/snapshots/*")))[-1])
TOOLS = [
    {"type": "function", "function": {"name": "file_read", "description": "Read a text file and return its contents.",
                                      "parameters": {"type": "object", "properties": {"path": {"type": "string"}},
                                                     "required": ["path"]}}},
    {"type": "function", "function": {"name": "shell", "description": "Run a shell command.",
                                      "parameters": {"type": "object", "properties": {"command": {"type": "string"}},
                                                     "required": ["command"]}}}]
docs = "\n".join(p.read_text(encoding="utf-8") for p in sorted((REPO / "docs" / "design").glob("*.md")))
CHUNK = 3000   # characters: about 1,450 tokens of this text (exp02 measured about 2 characters a token)


def conversation(rounds: int) -> list[dict]:
    messages = [{"role": "system", "content": "You are a coding agent. Use tools when needed."},
                {"role": "user", "content": "Read the design documents and summarise each."}]
    for i in range(rounds):
        messages.append({"role": "assistant", "content": "", "reasoning_content": "Next file.", "tool_calls": [
            {"id": f"c{i}", "type": "function", "function": {"name": "file_read",
                                                             "arguments": json.dumps({"path": f"docs/design/{i}.md"})}}]})
        at = (i * CHUNK) % max(1, len(docs) - CHUNK)
        messages.append({"role": "tool", "tool_call_id": f"c{i}", "content": docs[at:at + CHUNK]})
    return messages


code = TemplateChatFormat(load(PATH), {"enable_thinking": False})
template = copy.copy(code)
template._code = None
print("renderer:", "code" if code._code else "template")


def build(fmt, messages):
    prompt = fmt.render(messages, TOOLS)
    return fmt.tokens(messages, TOOLS, prompt)[0]


for rounds in (20, 88):
    messages = conversation(rounds)
    a, b = build(code, messages), build(template, messages)
    print(f"rounds {rounds}: messages {len(messages)} · tokens {len(a)} · equal {a == b}")
    for name, fmt in (("code", code), ("template", template)):
        times = []
        for _ in range(7):
            t = time.perf_counter()
            build(fmt, messages)
            times.append(time.perf_counter() - t)
        print(f"   {name:8s} median {statistics.median(times) * 1000:7.1f} ms · min {min(times) * 1000:7.1f} ms")
