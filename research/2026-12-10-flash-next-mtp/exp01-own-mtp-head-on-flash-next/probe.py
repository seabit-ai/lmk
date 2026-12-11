"""exp01: speed and draft acceptance per category. usage: probe.py <url> <model> <raw jsonl>
Each request streams at temperature 0 with the server's own effort setting; the draft counters of /lmk/v1/status are
read before and after every category, so a rate is never a total over categories.
Prints one line per category and writes one JSON line per request (the text is kept: generic prompts)."""
import hashlib, json, sys, time, urllib.request

URL, MODEL, OUT = sys.argv[1:4]
PROSE = ["Write a 300-word story about a lighthouse keeper who finds a message in a bottle.",
         "Explain in about 250 words how a bill becomes law in the United States.",
         "Describe a walk through a night market in Taipei in about 250 words.",
         "Write a 250-word letter from a grandmother to her grandson about learning to swim."]
CODE = ["Write a Python function merge_intervals(intervals) that merges overlapping [start, end] pairs, with three asserts.",
        "Write a Python class LRUCache(capacity) with get and put in O(1), with a short usage example.",
        "Write a Python function that parses an ISO 8601 date string without any library, and test it on two inputs.",
        "Write a bash script that prints the ten largest files under the current directory, with comments."]


def draft():
    return (json.load(urllib.request.urlopen(URL + "/lmk/v1/status", timeout=30)).get("draft")) or {"rounds": 0, "accepted": 0, "drafted": 0}


def ask(prompt):
    body = {"model": MODEL, "stream": True, "temperature": 0, "max_tokens": 1500, "messages": [{"role": "user", "content": prompt}]}
    req = urllib.request.Request(URL + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0, first, text, usage = time.time(), None, "", None
    for raw in urllib.request.urlopen(req, timeout=1800):
        line = raw.decode().strip()
        if not line.startswith("data: ") or line == "data: [DONE]":
            continue
        c = json.loads(line[6:])
        if c.get("usage"):
            usage = c["usage"]
        for ch in c.get("choices") or []:
            d = ch.get("delta") or {}
            piece = (d.get("reasoning_content") or "") + (d.get("content") or "")
            if piece:
                first = first or time.time()
                text += piece
    end = time.time()
    n = usage["completion_tokens"]
    return {"tokens": n, "ttft_s": round(first - t0, 2), "decode_tok_s": round((n - 1) / (end - first), 1), "sha": hashlib.sha256(text.encode()).hexdigest()[:10], "text": text}


with open(OUT, "w") as raw:
    for name, prompts in (("prose", PROSE), ("code", CODE)):
        before = draft()
        rows = []
        for p in prompts:
            r = ask(p); rows.append(r); raw.write(json.dumps({"category": name, "prompt": p, **r}) + "\n"); raw.flush()
        after = draft()
        acc, dra = after["accepted"] - before["accepted"], after["drafted"] - before["drafted"]
        tok = sum(r["tokens"] for r in rows)
        speeds = sorted(r["decode_tok_s"] for r in rows)
        print(f"{name:6s} requests {len(rows)} tokens {tok} decode tok/s median {speeds[len(speeds)//2]} "
              f"(min {speeds[0]} max {speeds[-1]}) draft accepted {acc} of {dra}" + (f" = {acc/dra:.0%}" if dra else ""), flush=True)
