"""exp10: one conversation of about 30k tokens with tools, sent to a temporary lmk; prints that request's
LmkChatDone numbers from the server's log. usage: probe.py <arm> <url> <server log>"""
import json
import sys
import time
import urllib.request
from pathlib import Path

ARM, URL, LOG = sys.argv[1], sys.argv[2], Path(sys.argv[3])
REPO = Path(__file__).resolve().parents[3]
TOOLS = [
    {"type": "function", "function": {"name": "file_read", "description": "Read a text file and return its contents.",
                                      "parameters": {"type": "object", "properties": {"path": {"type": "string"}},
                                                     "required": ["path"]}}},
    {"type": "function", "function": {"name": "shell", "description": "Run a shell command.",
                                      "parameters": {"type": "object", "properties": {"command": {"type": "string"}},
                                                     "required": ["command"]}}}]
# the design documents of the working tree: the same files for both servers, only the code differs
docs = "\n".join(p.read_text(encoding="utf-8") for p in sorted((REPO / "docs" / "design").glob("*.md")))
CHUNK = 6000
messages = [{"role": "system", "content": "You are a coding agent. Use tools when needed. (exp10 of prompt-from-code)"},
            {"role": "user", "content": "Read the design documents and summarise each."}]
for i in range(10):
    messages.append({"role": "assistant", "content": "", "reasoning_content": "Next file.", "tool_calls": [
        {"id": f"c{i}", "type": "function", "function": {"name": "file_read",
                                                         "arguments": json.dumps({"path": f"docs/design/{i}.md"})}}]})
    messages.append({"role": "tool", "tool_call_id": f"c{i}", "content": docs[i * CHUNK:(i + 1) * CHUNK]})
model = json.loads(urllib.request.urlopen(f"{URL}/v1/models", timeout=30).read())["data"][0]["id"]
purpose = f"pfc-exp10-{ARM}"
req = urllib.request.Request(f"{URL}/v1/chat/completions", data=json.dumps(
    {"model": model, "messages": messages, "tools": TOOLS, "max_tokens": 16}).encode(),
    headers={"Content-Type": "application/json", "X-Lmk-Purpose": purpose})
t = time.time()
urllib.request.urlopen(req, timeout=900).read()
seconds = time.time() - t
time.sleep(1)
done = [json.loads(line[line.index("{"):]) for line in LOG.read_text(encoding="utf-8", errors="replace").splitlines()
        if '"LmkChatDone"' in line and purpose in line][-1]
keep = ("promptTokens", "cachedTokens", "uncachedActual", "markerTextsInContent", "restoreSource", "restoredTokens",
        "matchedTokens", "restoreMs", "ttftMs")
print(ARM, f"{seconds:.1f}s", json.dumps({k: done.get(k) for k in keep}), flush=True)
