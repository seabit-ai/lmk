"""exp01: one long agent-shaped conversation against an OpenAI-compatible server, timed the way the user feels it.

The agent reviews lmk's own source (pinned to a commit) for concurrency bugs, reading one file per step with a tool.
Every request carries `tools`. Tool results are the next file in a fixed list whatever file the model asked for, so
every arm reads the same text; the assistant turns in the history are the model's own replies (its reasoning is not
sent back, as agents usually do).

Phase a: steps 0-8 (step 0 = system + task + README; steps 1-8 add one file each). The run script then restarts the
server. Phase b: steps 9-10, continuing the same conversation from the saved state.

Per step: prompt tokens, cached tokens when the server reports them, time to the first streamed piece of any kind
(reasoning, text or tool call), time to the end, completion tokens, tool calls.
usage: session.py <base url> <model id> <label> <phase a|b> <state.json> <out.jsonl> <lmk commit>"""
import json, subprocess, sys, time, urllib.request
from pathlib import Path

BASE, MODEL, LABEL, PHASE, STATE, OUT, COMMIT = sys.argv[1:8]
REPO = Path(__file__).resolve().parents[3]
FILES = ["lmk/server.py", "lmk/admission.py", "lmk/chat.py", "lmk/config.py", "lmk/persistcache.py", "lmk/board.py",
         "lmk/sampling.py", "lmk/splitter.py", "lmk/engine.py", "lmk/render.py"]
STEPS = {"a": range(0, 9), "b": range(9, 11)}[PHASE]
MAX_TOKENS = 1500
TOOLS = [
 {"type": "function", "function": {"name": "file_read", "description": "Read a text file and return its contents.",
  "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "max_lines": {"type": "integer"}}, "required": ["path"]}}},
 {"type": "function", "function": {"name": "file_edit", "description": "Replace old_text with new_text in a file. old_text must appear exactly once.",
  "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "old_text": {"type": "string"}, "new_text": {"type": "string"}}, "required": ["path", "old_text", "new_text"]}}},
]
SYSTEM = {"role": "system", "content": "You are kitten, a coding agent. Use tools when needed."}
TASK = ("Review this repository for concurrency bugs. Read the files one at a time with file_read. After each file, "
        "say in one or two sentences whether it has a concurrency bug, then read the next file. Start with "
        f"{FILES[0]}. Here is the README:\n\n")


def show(path):
    return subprocess.run(["git", "-C", str(REPO), "show", f"{COMMIT}:{path}"], capture_output=True, text=True, check=True).stdout


def ask(messages):
    body = {"model": MODEL, "messages": messages, "tools": TOOLS, "max_tokens": MAX_TOKENS, "stream": True,
            "stream_options": {"include_usage": True}}
    req = urllib.request.Request(BASE + "/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0 = time.perf_counter(); first = None; text = []; calls = {}; usage = {}; finish = None
    with urllib.request.urlopen(req, timeout=1800) as r:
        for line in r:
            line = line.decode().strip()
            if not line.startswith("data:") or line == "data: [DONE]":
                continue
            d = json.loads(line[5:])
            usage = d.get("usage") or usage
            for c in d.get("choices") or []:
                delta = c.get("delta") or {}
                finish = c.get("finish_reason") or finish
                if first is None and (delta.get("content") or delta.get("reasoning_content") or delta.get("tool_calls")):
                    first = time.perf_counter()
                if delta.get("content"):
                    text.append(delta["content"])
                for tc in delta.get("tool_calls") or []:
                    slot = calls.setdefault(tc.get("index", 0), {"id": None, "name": "", "arguments": ""})
                    slot["id"] = tc.get("id") or slot["id"]
                    fn = tc.get("function") or {}
                    slot["name"] += fn.get("name") or ""
                    slot["arguments"] += fn.get("arguments") or ""
    end = time.perf_counter()
    tool_calls = [{"id": c["id"] or f"call_{i}", "type": "function", "function": {"name": c["name"], "arguments": c["arguments"]}}
                  for i, c in sorted(calls.items())]
    reply = {"role": "assistant", "content": "".join(text)}
    if tool_calls:
        reply["tool_calls"] = tool_calls
    details = usage.get("prompt_tokens_details") or {}
    row = {"prompt_tokens": usage.get("prompt_tokens"), "cached_tokens": details.get("cached_tokens"),
           "completion_tokens": usage.get("completion_tokens"), "ttft_s": round(first - t0, 2) if first else None,
           "total_s": round(end - t0, 2), "finish": finish, "tool_calls": [(c["function"]["name"], c["function"]["arguments"][:80]) for c in tool_calls],
           "text_start": reply["content"][:100]}
    return reply, row


state = json.loads(Path(STATE).read_text()) if PHASE == "b" else {"messages": [SYSTEM, {"role": "user", "content": TASK + show("README.md")}]}
messages = state["messages"]
with open(OUT, "a") as f:
    for step in STEPS:
        if step > 0:
            path, last = FILES[step - 1], messages[-1]
            if last.get("tool_calls"):
                first_call = last["tool_calls"][0]["id"]
                for c in last["tool_calls"]:
                    messages.append({"role": "tool", "tool_call_id": c["id"],
                                     "content": show(path) if c["id"] == first_call else "(only one file is read per step)"})
            else:
                messages.append({"role": "user", "content": f"Here is {path}:\n\n{show(path)}\n\nContinue the review."})
        reply, row = ask(messages)
        messages.append(reply)
        row = {"label": LABEL, "phase": PHASE, "step": step, **row}
        f.write(json.dumps(row) + "\n"); f.flush()
        print(json.dumps(row), flush=True)
        Path(STATE).write_text(json.dumps({"messages": messages}))
