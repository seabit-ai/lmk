"""exp19: fetch only the mtp.* tensors of Qwen/Qwen4-35B-A3B by HTTP byte range (1.72 GB instead of the 9.75 GB
of the three shards that hold them) and write them as one safetensors file with a matching index.
usage: fetch_mtp.py <output folder>   (config.json of the official repo is fetched alongside)"""
import hashlib
import json
import struct
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO, REVISION = "Qwen/Qwen4-35B-A3B", "main"
SHARDS = (31, 32, 33)   # the shards model.safetensors.index.json maps mtp.* to
CHUNK = 32 * 1024 * 1024


def url(name):
    return f"https://huggingface.co/{REPO}/resolve/{REVISION}/{name}"


def fetch(name, start, end):
    for attempt in range(5):
        try:
            req = urllib.request.Request(url(name), headers={"Range": f"bytes={start}-{end}"})
            data = urllib.request.urlopen(req, timeout=120).read()
            if len(data) == end - start + 1:
                return data
        except OSError:
            pass
    raise SystemExit(f"could not fetch {name} bytes {start}-{end}")


out = Path(sys.argv[1]).expanduser()
out.mkdir(parents=True, exist_ok=True)
for small in ("config.json", "generation_config.json"):
    (out / small).write_bytes(urllib.request.urlopen(url(small)).read())

tensors = []   # (key, shard name, absolute start, absolute end, entry)
for n in SHARDS:
    name = f"model-{n:05d}-of-00033.safetensors"
    header_len = struct.unpack("<Q", fetch(name, 0, 7))[0]
    header = json.loads(fetch(name, 8, 8 + header_len - 1))
    for key, entry in header.items():
        if key.startswith("mtp."):
            a, b = entry["data_offsets"]
            tensors.append((key, name, 8 + header_len + a, 8 + header_len + b - 1, entry))
tensors.sort()

new_header, offset, jobs = {"__metadata__": {"format": "pt"}}, 0, []
for key, name, start, end, entry in tensors:
    size = end - start + 1
    new_header[key] = {"dtype": entry["dtype"], "shape": entry["shape"], "data_offsets": [offset, offset + size]}
    for a in range(start, end + 1, CHUNK):
        jobs.append((name, a, min(a + CHUNK - 1, end), offset + (a - start)))
    offset += size
blob = json.dumps(new_header, separators=(",", ":")).encode()
blob += b" " * (-len(blob) % 8)
target = out / "model.safetensors"
with open(target, "wb") as f:
    f.write(struct.pack("<Q", len(blob)) + blob)
    f.truncate(8 + len(blob) + offset)
base = 8 + len(blob)


def work(job):
    name, a, b, at = job
    data = fetch(name, a, b)
    with open(target, "r+b") as f:
        f.seek(base + at)
        f.write(data)
    return len(data)


with ThreadPoolExecutor(8) as pool:
    done = sum(pool.map(work, jobs))
(out / "model.safetensors.index.json").write_text(json.dumps(
    {"metadata": {"format": "pt"}, "weight_map": {key: "model.safetensors" for key, *_ in tensors}}, indent=1))
print(f"{len(tensors)} tensors, {done:,} bytes, sha256 {hashlib.sha256(target.read_bytes()).hexdigest()}")
