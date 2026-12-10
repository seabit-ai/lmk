"""exp04: exp02's ask.py for a server that wants a key and takes the effort per request. Each prompt (category|prompt per line, # = comment) SAMPLES times at the model's default sampling, seeds 1..N,
with one tool, web_search, that is never executed. usage: ask.py <url> <model> <prompts file> <answers.md, outside the repo>
env ASK_API_KEY (never printed), ASK_EFFORT → prints one line per sample with no text of the prompt or the answer: category, seed, called / no-call, tokens."""
import json, os, sys, urllib.request
url, model, prompts, out_path = sys.argv[1:5]
SAMPLES = 5
TOOLS = [{"type": "function", "function": {"name": "web_search", "description": "Search the web. Returns the top results with titles, URLs and snippets.",
          "parameters": {"type": "object", "properties": {"query": {"type": "string", "description": "the search query"}}, "required": ["query"]}}}]
SYSTEM = "You are a helpful assistant. You have a web search tool; use it when the user asks you to find something online."
out = open(out_path, "w")
for line in open(prompts, encoding="utf-8"):
    line = line.strip()
    if not line or line.startswith("#"): continue
    cat, prompt = line.split("|", 1)
    for seed in range(1, SAMPLES + 1):
        body = {"model": model, "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
                "tools": TOOLS, "max_tokens": 2000, "seed": seed, "reasoning_effort": os.environ["ASK_EFFORT"]}
        req = urllib.request.Request(url + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["ASK_API_KEY"]})
        d = json.load(urllib.request.urlopen(req, timeout=1800))
        m, fin = d["choices"][0]["message"], d["choices"][0].get("finish_reason")
        calls = m.get("tool_calls") or []
        names = ",".join(c["function"]["name"] for c in calls)
        outcome = "called" if calls else "no-call"
        out.write(f"## [{cat}] seed {seed} · {outcome} [{fin}]\n**prompt**: {prompt}\n\n**tool calls**: {json.dumps([c['function'] for c in calls], ensure_ascii=False)}\n\n"
                  f"**answer** ({d['usage']['completion_tokens']} tokens):\n\n{m.get('content') or ''}\n\n"
                  f"<details><summary>thinking</summary>\n\n{m.get('reasoning_content') or ''}\n\n</details>\n\n"); out.flush()
        print(f"{cat:16s} seed {seed} {outcome:8s} {names:12s} {fin:10s} {d['usage']['completion_tokens']:5d} tokens", flush=True)
