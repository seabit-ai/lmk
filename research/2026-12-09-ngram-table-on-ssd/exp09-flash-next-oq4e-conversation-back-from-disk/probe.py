"""exp09: send one fixed prompt of about N tokens. usage: probe.py <url> <model> <sentences>"""
import json, sys, urllib.request
url, model, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
text = "".join(f"Ledger line {i}: the harbour office logged crate {i * 7919 % 10007} at dock {i % 13}. " for i in range(n))
body = {"model": model, "temperature": 0, "max_tokens": 8,
        "messages": [{"role": "system", "content": text}, {"role": "user", "content": "Reply with the word ready."}]}
req = urllib.request.Request(url + "/v1/chat/completions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
d = json.loads(urllib.request.urlopen(req, timeout=1800).read())
print(n, d["usage"], repr(d["choices"][0]["message"]["content"]))
