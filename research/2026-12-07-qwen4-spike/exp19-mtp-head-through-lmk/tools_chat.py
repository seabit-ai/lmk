"""exp19: a two-step chat with `tools` against a running lmk; prints the draft counters before and after, so the
acceptance of this request shape is reported on its own. usage: tools_chat.py <base url>"""
import json
import sys
import urllib.request

URL = sys.argv[1]
TOOLS = [{"type": "function", "function": {"name": "file_read", "description": "Read a text file.",
                                           "parameters": {"type": "object", "properties": {"path": {"type": "string"}},
                                                          "required": ["path"]}}}]
CALC = "def amount(hours, rate):\n    total = 0\n    for h in hours:\n        total += h * rate\n    return round(total, 2)\n"


def get(path):
    return json.load(urllib.request.urlopen(URL + path, timeout=30))


def chat(messages):
    model = get("/v1/models")["data"][0]["id"]
    body = json.dumps({"model": model, "messages": messages, "tools": TOOLS, "max_tokens": 600, "temperature": 0}).encode()
    req = urllib.request.Request(URL + "/v1/chat/completions", body, {"content-type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=600))


def draft():
    return get("/lmk/v1/status").get("draft")


print("draft before", json.dumps(draft()))
messages = [{"role": "user", "content": "Read calc.py and explain in five sentences what amount() does, then rewrite it "
                                        "with a generator expression and type hints."}]
first = chat(messages)
msg = first["choices"][0]["message"]
print("step 1", first["choices"][0]["finish_reason"], json.dumps(msg.get("tool_calls"))[:300], first["usage"])
print("draft after step 1", json.dumps(draft()))
if msg.get("tool_calls"):
    messages += [msg, {"role": "tool", "tool_call_id": msg["tool_calls"][0]["id"], "content": CALC}]
    second = chat(messages)
    print("step 2", second["choices"][0]["finish_reason"], second["usage"])
    print(second["choices"][0]["message"].get("content"))
    print("draft after step 2", json.dumps(draft()))
