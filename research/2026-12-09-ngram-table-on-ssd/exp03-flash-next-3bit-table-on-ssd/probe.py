"""exp03 (as exp02): the 30k conversation of exp01, sent once; prints totalMs from the server's log.
usage: probe.py <name> <word> <url> <server log>"""
import json
import sys
import time
import urllib.request
from pathlib import Path

NAME, WORD, URL, LOG = sys.argv[1], sys.argv[2], sys.argv[3], Path(sys.argv[4])
REPO = Path(__file__).resolve().parents[3]
TOOLS = [
    {"type": "function", "function": {"name": "file_read", "description": "Read a text file and return its contents.",
                                      "parameters": {"type": "object", "properties": {"path": {"type": "string"}},
                                                     "required": ["path"]}}},
    {"type": "function", "function": {"name": "shell", "description": "Run a shell command.",
                                      "parameters": {"type": "object", "properties": {"command": {"type": "string"}},
                                                     "required": ["command"]}}}]
docs = "\n".join(p.read_text(encoding="utf-8") for p in sorted((REPO / "docs" / "design").glob("*.md")))
messages = [{"role": "system", "content": f"You are a {WORD} agent. Use tools when needed. (exp01 of ngram-table-on-ssd)"},
            {"role": "user", "content": "Read the design documents and summarise each."}]
for i in range(10):
    messages.append({"role": "assistant", "content": "", "tool_calls": [
        {"id": f"c{i}", "type": "function", "function": {"name": "file_read",
                                                         "arguments": json.dumps({"path": f"docs/design/{i}.md"})}}]})
    messages.append({"role": "tool", "tool_call_id": f"c{i}", "content": docs[i * 6000:(i + 1) * 6000]})
model = json.loads(urllib.request.urlopen(f"{URL}/v1/models", timeout=30).read())["data"][0]["id"]
purpose = f"ngt-exp03-{NAME}"
req = urllib.request.Request(f"{URL}/v1/chat/completions", data=json.dumps(
    {"model": model, "messages": messages, "tools": TOOLS, "max_tokens": 16}).encode(),
    headers={"Content-Type": "application/json", "X-Lmk-Purpose": purpose})
urllib.request.urlopen(req, timeout=3600).read()
time.sleep(1)
done = [json.loads(line[line.index("{"):]) for line in LOG.read_text(encoding="utf-8", errors="replace").splitlines()
        if '"LmkChatDone"' in line and purpose in line][-1]
print(NAME, json.dumps({k: done.get(k) for k in ("promptTokens", "cachedTokens", "completionTokens", "totalMs")}), flush=True)
