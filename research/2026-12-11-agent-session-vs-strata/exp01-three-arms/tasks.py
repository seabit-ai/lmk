"""exp12: three agent-shaped tasks against a running lmk, N rounds, the model's default sampling (no sampling
parameter sent). usage: tasks.py <url> <model> <rounds> <raw-prefix>  → one JSON line per round + a tally."""
import json, sys, urllib.request

URL, MODEL, ROUNDS, PREFIX = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
TOOLS = [
 {"type": "function", "function": {"name": "file_read", "description": "Read a text file and return its contents.",
  "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "max_lines": {"type": "integer"}}, "required": ["path"]}}},
 {"type": "function", "function": {"name": "file_edit", "description": "Replace old_text with new_text in a file. old_text must appear exactly once.",
  "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "old_text": {"type": "string"}, "new_text": {"type": "string"}}, "required": ["path", "old_text", "new_text"]}}},
]
SYSTEM = {"role": "system", "content": "You are kitten, a coding agent. Use tools when needed."}
FILE = "# notes\n- ship lmk\n- buy oat milk\n- call mom"


def chat(messages):
    body = {"model": MODEL, "messages": messages, "tools": TOOLS, "max_tokens": 4000}
    req = urllib.request.Request(f"{URL}/v1/chat/completions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    d = json.loads(urllib.request.urlopen(req, timeout=900).read())
    m = d["choices"][0]["message"]
    calls = [(c["function"]["name"], json.loads(c["function"]["arguments"])) for c in (m.get("tool_calls") or [])]
    return m, calls, d["usage"]["completion_tokens"]


tally = {"t1": 0, "t2": 0, "t3": 0}
with open(PREFIX + ".jsonl", "w") as raw:
    for r in range(ROUNDS):
        row = {"round": r}
        ask = {"role": "user", "content": "In notes.md, change the milk item to say 'buy almond milk'. Read the file first."}
        m, calls, n = chat([SYSTEM, ask])
        row["t1_step1"], row["t1_step1_tokens"] = calls, n
        ok = len(calls) == 1 and calls[0][0] == "file_read" and calls[0][1].get("path") == "notes.md"
        if ok:
            m2, calls2, n2 = chat([SYSTEM, ask, m, {"role": "tool", "tool_call_id": m["tool_calls"][0]["id"], "content": FILE}])
            row["t1_step2"], row["t1_step2_tokens"] = calls2, n2
            a = calls2[0][1] if len(calls2) == 1 and calls2[0][0] == "file_edit" else {}
            # old_text must be in the file exactly once, and the edit must produce the asked line
            ok = bool(a) and FILE.count(a.get("old_text", "\0")) == 1 and "buy almond milk" in FILE.replace(a["old_text"], a.get("new_text", ""))
        row["t1_ok"] = ok
        m, calls, n = chat([SYSTEM, {"role": "user", "content": "In one sentence, what does 'idempotent' mean?"}])
        row["t2"], row["t2_tokens"], row["t2_answer"] = calls, n, (m.get("content") or "")[:200]
        row["t2_ok"] = not calls and bool((m.get("content") or "").strip())
        m, calls, n = chat([SYSTEM, {"role": "user", "content": "Show me the first 5 lines of notes.md."}])
        row["t3"], row["t3_tokens"] = calls, n
        row["t3_ok"] = len(calls) == 1 and calls[0][0] == "file_read" and calls[0][1].get("max_lines") == 5 and type(calls[0][1]["max_lines"]) is int
        for t in tally:
            tally[t] += bool(row[f"{t}_ok"])
        raw.write(json.dumps(row) + "\n"); raw.flush()
print(json.dumps({"rounds": ROUNDS, **tally}))
