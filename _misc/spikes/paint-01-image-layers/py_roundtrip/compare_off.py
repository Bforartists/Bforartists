# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Compare the PNGs of u3_off_compare.py of two builds (labels new / old), pixel by pixel. Plain python + numpy is not
available outside Blender, so run it with the build:  bforartists.exe -b --python compare_off.py"""
import glob
import os

import bpy
import numpy as np

OUT = r"D:\bfa_wt\paint-spike\tmp_ui\off"
bad = 0
for p in sorted(glob.glob(os.path.join(OUT, "new_*.png"))):
    q = p.replace("new_", "old_")
    if not os.path.exists(q):
        print("RESULT FAIL missing", q)
        bad += 1
        continue
    a, b = bpy.data.images.load(p), bpy.data.images.load(q)
    same_size = tuple(a.size) == tuple(b.size)
    d = 0.0
    if same_size:
        x = np.empty(a.size[0] * a.size[1] * 4, np.float32); a.pixels.foreach_get(x)
        y = np.empty_like(x); b.pixels.foreach_get(y)
        d = float(np.abs(x - y).max())
    ok = same_size and d < 1e-6
    bad += 0 if ok else 1
    print("RESULT %s %s same size %s max pixel difference %.6f" % ("PASS" if ok else "FAIL", os.path.basename(p), same_size, d))
print("RESULT SUMMARY off_compare: %d failed" % bad)
