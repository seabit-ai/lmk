"""exp24: one five-turn conversation against a running lmk, one request after another. usage: probe.py <url>"""
import json
import os
import sys
import urllib.request

URL = sys.argv[1]
TOOLS = [{"type": "function", "function": {"name": "file_read", "description": "Read a text file.",
                                           "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}}]
NOTES = "- the harbour office opens at 7\n- berth 4 is closed for repairs until Friday\n- pilot on duty: Ostrea\n"
model = json.load(urllib.request.urlopen(URL + "/v1/models"))["data"][0]["id"]


def chat(messages):
    body = json.dumps({"model": model, "messages": messages, "tools": TOOLS, "max_tokens": 1500}).encode()
    reply = json.load(urllib.request.urlopen(urllib.request.Request(URL + "/v1/chat/completions", body, {"content-type": "application/json"}), timeout=600))
    msg = reply["choices"][0]["message"]
    print(json.dumps({"turn": len([m for m in messages if m["role"] in ("user", "tool")]), "usage": reply["usage"],
                      "finish": reply["choices"][0]["finish_reason"], "toolCalls": bool(msg.get("tool_calls")),
                      "content": (msg.get("content") or "")[:120]}, ensure_ascii=False), flush=True)
    if os.environ.get("CONTENT_ONLY"):   # what a client does that sends back only what the API standard names
        msg = {k: v for k, v in msg.items() if k in ("role", "content", "tool_calls")}
    return msg


msgs = [{"role": "system", "content": "You are a careful assistant working in a small project folder."},
        {"role": "user", "content": "In two sentences: what is a berth in a harbour?"}]
msgs.append(chat(msgs))
msgs.append({"role": "user", "content": "And a quay? Two sentences."})
msgs.append(chat(msgs))
msgs.append({"role": "user", "content": "Now read notes.md with the tool and tell me which berth is closed."})
msg = chat(msgs)
msgs.append(msg)
if msg.get("tool_calls"):
    msgs.append({"role": "tool", "tool_call_id": msg["tool_calls"][0]["id"], "content": NOTES})
    msgs.append(chat(msgs))
msgs.append({"role": "user", "content": "Who is the pilot on duty? One word."})
msgs.append(chat(msgs))
