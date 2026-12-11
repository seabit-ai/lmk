"""exp10: one agent-shaped request whose prompt is a slice of a Python stdlib file behind a nonce; 1 token out.
Prints the server's LmkChatDone numbers and the system's page-ins during the request.
usage: probe.py <name> <stdlib file | bench> <nonce> <url> <server log>"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

NAME, FILE, NONCE, URL, LOG = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], Path(sys.argv[5])
CHARS = 40_000  # about 10k tokens, the size of ASV exp01's first step
TOOLS = [{"type": "function", "function": {"name": "file_read", "description": "Read a text file and return its contents.",
                                           "parameters": {"type": "object", "properties": {"path": {"type": "string"}},
                                                          "required": ["path"]}}}]


def pageins():
    out = subprocess.run(["vm_stat"], capture_output=True, text=True).stdout
    return int(re.search(r"Pageins:\s+(\d+)", out).group(1))


if FILE == "bench":  # lmk bench's cold probe, as bench sends it: one user message, no tools
    from lmk.bench import probe_prompt
    messages, TOOLS = [{"role": "user", "content": probe_prompt(NONCE)}], None
else:
    text = Path(os.path.dirname(os.__file__), FILE).read_text(encoding="utf-8")[:CHARS]
    messages = [{"role": "system", "content": f"Review {NONCE}. You are a coding agent. Use tools when needed."},
                {"role": "user", "content": f"Review this file for concurrency bugs:\n\n{text}"}]
model = json.loads(urllib.request.urlopen(f"{URL}/v1/models", timeout=30).read())["data"][0]["id"]
purpose = f"ngt-exp10-{NAME}"
req = urllib.request.Request(f"{URL}/v1/chat/completions", data=json.dumps(
    {"model": model, "messages": messages, "max_tokens": 1, **({"tools": TOOLS} if TOOLS else {})}).encode(),
    headers={"Content-Type": "application/json", "X-Lmk-Purpose": purpose})
before = pageins()
urllib.request.urlopen(req, timeout=3600).read()
after = pageins()
time.sleep(1)
done = [json.loads(line[line.index("{"):]) for line in LOG.read_text(encoding="utf-8", errors="replace").splitlines()
        if '"LmkChatDone"' in line and purpose in line][-1]
new = done["promptTokens"] - done["cachedTokens"]
print(NAME, json.dumps({"file": FILE, "promptTokens": done["promptTokens"], "cachedTokens": done["cachedTokens"],
                        "ttftMs": done["ttftMs"], "readTokS": round(new / done["ttftMs"] * 1000),
                        "pageins": after - before}), flush=True)
