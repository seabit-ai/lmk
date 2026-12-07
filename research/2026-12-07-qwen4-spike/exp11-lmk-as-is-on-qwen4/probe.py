"""exp11: an agent-shaped conversation against a running lmk; prints one JSON line per step."""
import json, sys, time, urllib.request

URL, MODEL = sys.argv[1].rstrip("/") + "/v1/chat/completions", sys.argv[2]
TOOLS = [{"type": "function", "function": {
    "name": "read_file", "description": "Read a file from disk",
    "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}}]


def call(messages, tools=None, max_tokens=1500):
    body = {"model": MODEL, "messages": messages, "max_tokens": max_tokens, "temperature": 0}
    if tools:
        body["tools"] = tools
    t = time.time()
    try:
        r = urllib.request.urlopen(urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=900)
        d = json.load(r)
    except urllib.error.HTTPError as e:
        return {"error": e.code, "body": e.read().decode()[:400]}, None
    m = d["choices"][0]["message"]
    u = d["usage"]
    return {"s": round(time.time() - t, 2), "prompt": u["prompt_tokens"], "cached": u["prompt_tokens_details"]["cached_tokens"],
            "completion": u["completion_tokens"], "finish": d["choices"][0]["finish_reason"],
            "reasoning_chars": len(m.get("reasoning_content") or ""), "content": (m.get("content") or "")[:160],
            "tool_calls": [(c["function"]["name"], c["function"]["arguments"]) for c in m.get("tool_calls") or []]}, m


def out(label, row):
    print(json.dumps({"step": label, **row}), flush=True)


row, _ = call([{"role": "user", "content": "A train leaves at 14:10 and arrives at 16:45. How long is the trip? One sentence."}])
out("plain", row)

for keep_reasoning in (True, False):
    tag = "kept" if keep_reasoning else "dropped"
    msgs = [{"role": "system", "content": "You are a coding agent. Use tools when you need file contents. Keep answers short."},
            {"role": "user", "content": f"({tag}) What port does config/app.yaml set? Read the file first."}]
    row, m = call(msgs, TOOLS)
    out(f"{tag}-1-call", row)
    if m is None or not m.get("tool_calls"):
        continue
    if not keep_reasoning:
        m = {k: v for k, v in m.items() if k != "reasoning_content"}
    msgs += [m, {"role": "tool", "tool_call_id": m["tool_calls"][0]["id"], "content": "server:\n  port: 8443\n  host: 0.0.0.0\n"}]
    row, m = call(msgs, TOOLS)
    out(f"{tag}-2-answer", row)
    if m is None:
        continue
    if not keep_reasoning:
        m = {k: v for k, v in m.items() if k != "reasoning_content"}
    msgs += [m, {"role": "user", "content": "Now write a Python function that returns that port as an int from the YAML text, no libraries."}]
    row, m = call(msgs, TOOLS)
    out(f"{tag}-3-code", row)
