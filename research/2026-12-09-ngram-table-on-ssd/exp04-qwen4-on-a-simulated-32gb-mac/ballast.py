"""exp04: pin this many GiB of memory (mlock) until killed, so the rest of the machine is what a smaller Mac has.
usage: ballast.py <GiB>"""
import ctypes
import mmap
import sys
import time

n = int(sys.argv[1]) << 30
libc = ctypes.CDLL(None, use_errno=True)
libc.mmap.restype = ctypes.c_void_p
libc.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_longlong]
libc.mlock.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
addr = libc.mmap(None, n, mmap.PROT_READ | mmap.PROT_WRITE, mmap.MAP_PRIVATE | mmap.MAP_ANON, -1, 0)
if libc.mlock(addr, n):
    raise OSError(ctypes.get_errno(), "mlock")
print("pinned", sys.argv[1], "GiB", flush=True)
time.sleep(3600)   # the run is far shorter; a forgotten ballast lets go by itself
