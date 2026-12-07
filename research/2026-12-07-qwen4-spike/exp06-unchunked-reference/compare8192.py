"""exp06: total-variation distance of each chunk's top-10 first-token distribution against chunk 8192 (unchunked for these prompts)."""
import json
import math
import sys
from pathlib import Path


def dist(top):
    p = {t["id"]: math.exp(t["logprob"]) for t in top}
    return p, {t["id"]: t["text"] for t in top}


def tv(p, q):
    ids = set(p) | set(q)
    inside = sum(abs(p.get(i, 0.0) - q.get(i, 0.0)) for i in ids)
    return 0.5 * (inside + abs((1 - sum(p.values())) - (1 - sum(q.values()))))


for path in sorted(Path(sys.argv[1]).glob("*.jsonl")):
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.startswith("{")]
    print(path.stem)
    for rules in (80, 360):
        by_chunk = {r["chunk"]: r for r in rows if r.get("rules") == rules}
        if 8192 not in by_chunk:
            continue
        ref, _ = dist(by_chunk[8192]["top"])
        for chunk in (8192, 4096, 2048):
            if chunk not in by_chunk:
                continue
            p, names = dist(by_chunk[chunk]["top"])
            best = max(p, key=p.get)
            second = sorted(p.values())[-2]
            print(f"  prompt {by_chunk[chunk]['promptTokens']:>5} tok  chunk {chunk:>4}: top {names[best]!r} p={p[best]:.4f}  "
                  f"second p={second:.4f}  TV vs 8192 = {tv(p, ref):.4f}")
