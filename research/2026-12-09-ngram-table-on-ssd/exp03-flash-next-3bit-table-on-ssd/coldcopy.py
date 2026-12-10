"""exp02: copy a model directory so that the copy's weight files are not in the file cache.
usage: coldcopy.py <model dir> <new dir>"""
import fcntl
import os
import shutil
import sys
from pathlib import Path

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
dst.mkdir(parents=True)
for f in sorted(src.iterdir()):
    if f.is_dir():
        shutil.copytree(f, dst / f.name)
    elif f.suffix != ".safetensors":
        shutil.copy2(f, dst / f.name)
    else:
        with open(f, "rb", buffering=0) as a, open(dst / f.name, "wb", buffering=0) as b:
            fcntl.fcntl(a, fcntl.F_NOCACHE, 1)
            fcntl.fcntl(b, fcntl.F_NOCACHE, 1)
            while chunk := a.read(64 << 20):
                b.write(chunk)
            os.fsync(b.fileno())
        print(f.name, (dst / f.name).stat().st_size, flush=True)
