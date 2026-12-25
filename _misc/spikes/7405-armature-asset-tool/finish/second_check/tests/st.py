# SPDX-License-Identifier: GPL-2.0-or-later
"""absolute paths inside a (compressed) blend file"""
import sys, re
try:
    import zstandard
    dec = lambda b: zstandard.ZstdDecompressor().stream_reader(b, read_across_frames=True).read()
except ImportError:
    from compression import zstd
    dec = zstd.decompress
for f in sys.argv[sys.argv.index("--") + 1:]:
    b = open(f, "rb").read()
    if b[:4] == b"\x28\xb5\x2f\xfd": b = dec(b)
    print("ST", f, len(b), sorted({m.group().decode("latin1")[:160] for m in re.finditer(rb"[A-Za-z]:[\\/][\x20-\x7e]{4,}", b)})[:20])
