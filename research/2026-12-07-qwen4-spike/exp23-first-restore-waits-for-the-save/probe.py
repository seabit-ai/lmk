"""exp23: exp13's probe with pauses (env PAUSE_A before step 2, PAUSE_B before a fourth step). usage: probe.py <url> <model> <approx_tokens>  → one JSON line per step."""
import json
import time
import os, sys, time, urllib.request

URL, MODEL = sys.argv[1].rstrip("/") + "/v1/chat/completions", sys.argv[2]
ITEMS = ["brass hinges", "oak dowels", "copper washers", "linen thread", "glass beads", "steel brackets", "cork sheets", "wax blocks"]
PLACES = ["north rack", "loading bay", "upper shelf", "cold room", "back office", "east dock", "mezzanine", "yard"]


def filler(i):
    return f"{i}. Crate {i * 7919 % 100000:05d} holds {i % 37 + 3} boxes of {ITEMS[i % 8]} and sits on the {PLACES[i * 5 % 8]}, checked on day {i % 365 + 1}."


def stream(messages):
    body = {"model": MODEL, "messages": messages, "max_tokens": 1500, "temperature": 0, "stream": True}
    t0 = time.time(); first = None; content = ""; usage = None
    r = urllib.request.urlopen(urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=3600)
    for line in r:
        line = line.decode().strip()
        if not line.startswith("data: ") or line == "data: [DONE]":
            continue
        c = json.loads(line[6:])
        if c.get("usage"):
            usage = c["usage"]
        for ch in c.get("choices") or []:
            d = ch.get("delta") or {}
            if (d.get("content") or d.get("reasoning_content")) and first is None:
                first = time.time() - t0
            content += d.get("content") or ""
    return {"first_s": round(first or -1, 2), "total_s": round(time.time() - t0, 2), "prompt": usage["prompt_tokens"],
            "cached": usage["prompt_tokens_details"]["cached_tokens"], "completion": usage["completion_tokens"]}, content


for approx in map(int, sys.argv[3:]):
    lines = [filler(i) for i in range(1, approx // 33)]          # ~33 tokens a line, measured on the first run's usage
    code = f"MAGPIE-{approx}"
    lines.insert(40, f"Note for the auditor: the code word for this inventory is {code}.")
    msgs = [{"role": "user", "content": "Here is an inventory.\n\n" + "\n".join(lines) + "\n\nWhat is the code word for this inventory? Answer with the code word only."}]
    try:
        row, answer = stream(msgs)
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"size": approx, "step": 1, "error": repr(e)[:300]}), flush=True); continue
    row["tok_s"] = round((row["prompt"] - row["cached"]) / row["first_s"]) if row["first_s"] > 0 else None
    print(json.dumps({"size": approx, "step": 1, **row, "answer": answer[:80], "right": code in answer}), flush=True)
    time.sleep(float(os.environ.get("PAUSE_A", 0)))
    msgs += [{"role": "assistant", "content": answer}, {"role": "user", "content": "Which place does line 12 name? A few words."}]
    row, answer = stream(msgs)
    print(json.dumps({"size": approx, "step": 2, **row, "answer": answer[:80], "right": PLACES[12 * 5 % 8] in answer}), flush=True)
    msgs += [{"role": "assistant", "content": answer}, {"role": "user", "content": "And which item is in the crate on line 30? A few words."}]
    row, answer = stream(msgs)
    print(json.dumps({"size": approx, "step": 3, **row, "answer": answer[:80], "right": ITEMS[30 % 8] in answer}), flush=True)
    time.sleep(float(os.environ.get("PAUSE_B", 0)))
    msgs += [{"role": "assistant", "content": answer}, {"role": "user", "content": "And the place on line 20? A few words."}]
    row, answer = stream(msgs)
    print(json.dumps({"size": approx, "step": 4, **row, "answer": answer[:80], "right": PLACES[20 * 5 % 8] in answer}), flush=True)
