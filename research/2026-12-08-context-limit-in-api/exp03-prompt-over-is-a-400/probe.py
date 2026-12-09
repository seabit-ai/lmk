"""exp03 (exp02 unchanged): three request shapes against an lmk whose engine fitted 4,096 tokens, streaming and not. Prints one JSON line per request."""
import json
import sys
import urllib.error
import urllib.request

BASE, MODEL = sys.argv[1], sys.argv[2]
LINE = "Shelf {i} holds item {j} in crate {k}. "


def prompt(approx_tokens: int) -> str:
    # about 17 tokens a sentence on this tokenizer (exp01: 2,496 tokens for 147 sentences)
    body = "".join(LINE.format(i=i, j=i * 7 % 101, k=i * 13 % 997) for i in range(approx_tokens // 17))
    return f"The code word is MAGPIE-{approx_tokens}. " + body + "What is the code word? Answer with the code word only."


def ask(name: str, approx_tokens: int, max_tokens: int, stream: bool) -> dict:
    body = {"model": MODEL, "messages": [{"role": "user", "content": prompt(approx_tokens)}], "temperature": 0,
            "max_tokens": max_tokens, "stream": stream}
    if name == "answer-over":
        body["messages"][0]["content"] += " Then count upwards from 1, one number per line, and do not stop."
    req = urllib.request.Request(f"{BASE}/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    out = {"case": name, "stream": stream, "asked_tokens": approx_tokens, "max_tokens": max_tokens}
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            raw = r.read().decode()
            out["http"] = r.status
    except urllib.error.HTTPError as e:
        return {**out, "http": e.code, "body": e.read().decode()[:600]}
    if not stream:
        d = json.loads(raw)
        if "choices" not in d:
            return {**out, "body": raw[:600]}
        c = d["choices"][0]
        return {**out, "finish": c.get("finish_reason"), "usage": d.get("usage"), "answer": (c["message"].get("content") or "")[:80]}
    text, finish, usage, errors = "", None, None, []
    for line in raw.split("\n"):
        if not line.startswith("data: ") or line == "data: [DONE]":
            continue
        d = json.loads(line[6:])
        if d.get("error"):
            errors.append(d["error"])
        for c in d.get("choices") or []:
            text += (c.get("delta") or {}).get("content") or ""
            finish = c.get("finish_reason") or finish
        usage = d.get("usage") or usage
    return {**out, "finish": finish, "usage": usage, "answer": text[:80], "errors": errors}


for stream in (False, True):
    for name, tokens, max_tokens in (("fits", 2000, 50), ("prompt-over", 6000, 50), ("answer-over", 3900, 1000)):
        print(json.dumps(ask(name, tokens, max_tokens, stream)), flush=True)
