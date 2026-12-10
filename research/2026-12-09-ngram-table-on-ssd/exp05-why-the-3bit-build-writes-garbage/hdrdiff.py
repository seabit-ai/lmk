"""Compare tensor names and logical shapes: a local build against a remote one (headers only)."""
import json, re, struct, sys, urllib.request, os, glob, collections
def get(url, rng=None):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"Range": f"bytes={rng}"} if rng else {}), timeout=60).read()
def remote(repo):
    out = {}
    files = [s["rfilename"] for s in json.loads(get(f"https://huggingface.co/api/models/{repo}"))["siblings"] if s["rfilename"].endswith(".safetensors")]
    for f in files:
        url = f"https://huggingface.co/{repo}/resolve/main/{f}"
        n = struct.unpack("<Q", get(url, "0-7"))[0]; out.update(json.loads(get(url, f"8-{7+n}")))
    return out
def local(d):
    out = {}
    for f in glob.glob(d + "/*.safetensors"):
        with open(f, "rb") as h:
            n = struct.unpack("<Q", h.read(8))[0]; out.update(json.loads(h.read(n)))
    return out
def norm(k): return re.sub(r"ngram_embedding\.shard_(\d+)", r"ngram_embedding.shards.\1", k)
a = {norm(k): v for k, v in local(sys.argv[1]).items() if k != "__metadata__"}
b = {norm(k): v for k, v in remote(sys.argv[2]).items() if k != "__metadata__"}
fam = lambda k: re.sub(r"\d+", "N", k)
print("only local:", collections.Counter(fam(k) for k in a if k not in b).most_common(12))
print("only remote:", collections.Counter(fam(k) for k in b if k not in a).most_common(12))
diff = collections.Counter()
for k in a:
    if k in b and not k.endswith((".weight", ".scales", ".biases")) or (k in b and a[k]["dtype"] != "U32" and b[k]["dtype"] != "U32"):
        if a[k]["shape"] != b[k]["shape"] or a[k]["dtype"] != b[k]["dtype"]:
            diff[(fam(k), a[k]["dtype"], str(a[k]["shape"]), b[k]["dtype"], str(b[k]["shape"]))] += 1
for d, n in diff.most_common(30): print(n, d)
# quantized on one side only
q = collections.Counter()
for k in a:
    if k.endswith(".weight") and k in b and (a[k]["dtype"] == "U32") != (b[k]["dtype"] == "U32"):
        q[(fam(k), a[k]["dtype"], b[k]["dtype"])] += 1
for d, n in q.most_common(30): print("quantized on one side:", n, d)
