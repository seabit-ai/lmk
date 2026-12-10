"""exp03 (exp01's probe; only `answers` is used here) against a temporary lmk. usage: probe.py read <arm> <url> <server log> | probe.py answers <arm> <url> <out.json>"""
import json
import sys
import time
import urllib.request
from pathlib import Path

MODE, ARM, URL, OUT = sys.argv[1], sys.argv[2], sys.argv[3], Path(sys.argv[4])
REPO = Path(__file__).resolve().parents[3]
TOOLS = [
    {"type": "function", "function": {"name": "file_read", "description": "Read a text file and return its contents.",
                                      "parameters": {"type": "object", "properties": {"path": {"type": "string"}},
                                                     "required": ["path"]}}},
    {"type": "function", "function": {"name": "shell", "description": "Run a shell command.",
                                      "parameters": {"type": "object", "properties": {"command": {"type": "string"}},
                                                     "required": ["command"]}}}]
MODEL = json.loads(urllib.request.urlopen(f"{URL}/v1/models", timeout=30).read())["data"][0]["id"]


def chat(body, purpose):
    req = urllib.request.Request(f"{URL}/v1/chat/completions", data=json.dumps({"model": MODEL, **body}).encode(),
                                 headers={"Content-Type": "application/json", "X-Lmk-Purpose": purpose})
    t = time.time()
    out = json.loads(urllib.request.urlopen(req, timeout=1800).read())
    return out, time.time() - t


if MODE == "read":
    # the design documents of the working tree, as ten tool results: about 30k tokens, the same for both arms
    docs = "\n".join(p.read_text(encoding="utf-8") for p in sorted((REPO / "docs" / "design").glob("*.md")))
    messages = [{"role": "system", "content": "You are a coding agent. Use tools when needed. (exp01 of ngram-table-on-ssd)"},
                {"role": "user", "content": "Read the design documents and summarise each."}]
    for i in range(10):
        messages.append({"role": "assistant", "content": "", "tool_calls": [
            {"id": f"c{i}", "type": "function", "function": {"name": "file_read",
                                                             "arguments": json.dumps({"path": f"docs/design/{i}.md"})}}]})
        messages.append({"role": "tool", "tool_call_id": f"c{i}", "content": docs[i * 6000:(i + 1) * 6000]})
    purpose = f"ngt-exp03-{ARM}"
    _, seconds = chat({"messages": messages, "tools": TOOLS, "max_tokens": 16}, purpose)
    time.sleep(1)
    done = [json.loads(line[line.index("{"):]) for line in OUT.read_text(encoding="utf-8", errors="replace").splitlines()
            if '"LmkChatDone"' in line and purpose in line][-1]
    keep = ("promptTokens", "cachedTokens", "uncachedActual", "restoreSource", "ttftMs")
    row = {k: done.get(k) for k in keep}
    row["readTokPerSec"] = round(done["uncachedActual"] / (done["ttftMs"] / 1000))
    print(ARM, f"{seconds:.1f}s", json.dumps(row), flush=True)
else:
    prompts = [
        ("prose", {"messages": [{"role": "user", "content": "Explain in one paragraph why the sky is blue."}]}),
        ("code", {"messages": [{"role": "user", "content": "Write a Python function that merges two sorted lists. Code only."}]}),
        ("list", {"messages": [{"role": "user", "content": "List the planets of the solar system with one fact each."}]}),
        ("chinese", {"messages": [{"role": "user", "content": "用三句话介绍一下长江。"}]}),
        ("tools", {"messages": [{"role": "system", "content": "You are a coding agent. Use tools when needed."},
                                {"role": "user", "content": "How many lines does README.md have? Find out."}], "tools": TOOLS}),
    ]
    answers = {}
    for name, body in prompts:
        out, _ = chat({**body, "temperature": 0, "seed": 1, "max_tokens": 200}, f"ngt-exp03-{ARM}-{name}")
        message = out["choices"][0]["message"]
        answers[name] = {"content": message.get("content"), "tool_calls": [c["function"] for c in message.get("tool_calls") or []],
                         "completion_tokens": out["usage"]["completion_tokens"]}
    OUT.write_text(json.dumps(answers, ensure_ascii=False, indent=1), encoding="utf-8")
    print(ARM, "answers written", {k: v["completion_tokens"] for k, v in answers.items()}, flush=True)
