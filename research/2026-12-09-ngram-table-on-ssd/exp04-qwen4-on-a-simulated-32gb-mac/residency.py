"""exp02: what share of the n-gram table's bytes the kernel holds in memory (mincore).
usage: residency.py <label> <ple-store.json>"""
import ctypes
import json
import math
import mmap
import os
import sys
from pathlib import Path

label, manifest_path = sys.argv[1], Path(sys.argv[2])
manifest = json.loads(manifest_path.read_text())
root = (manifest_path.parent / manifest["source_root"]).resolve()
ITEM = {"U32": 4, "BF16": 2, "U8": 1}
libc = ctypes.CDLL(None, use_errno=True)
libc.mmap.restype = ctypes.c_void_p
libc.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_longlong]
libc.mincore.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_char_p]
libc.munmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
PAGE = mmap.PAGESIZE
total = resident = 0
for shard in manifest["shards"]:
    for name in ("weight", "scales", "biases"):
        t = shard[name]
        size = math.prod(t["shape"]) * ITEM[t["dtype"]]
        start = t["offset"] // PAGE * PAGE
        length = t["offset"] + size - start
        fd = os.open(root / t["file"], os.O_RDONLY)
        addr = libc.mmap(None, length, mmap.PROT_READ, mmap.MAP_SHARED, fd, start)
        os.close(fd)
        if addr in (None, ctypes.c_void_p(-1).value):
            raise OSError(ctypes.get_errno(), "mmap")
        pages = (length + PAGE - 1) // PAGE
        vec = ctypes.create_string_buffer(pages)
        if libc.mincore(addr, length, vec):
            raise OSError(ctypes.get_errno(), "mincore")
        resident += sum(1 for b in vec.raw if b & 1) * PAGE
        total += pages * PAGE
        libc.munmap(addr, length)
print(f"{label}: {resident / 2**30:.2f} GiB of {total / 2**30:.2f} GiB of the table in memory ({100 * resident / total:.1f}%)", flush=True)
