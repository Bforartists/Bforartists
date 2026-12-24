# SPDX-License-Identifier: GPL-2.0-or-later
"""Vertex plots (front and side) of meshes, to read by eye which end of a limb is which. -- <blend> <out.png> <object names...>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
import numpy as np
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", args()[0]))
objs = [bpy.data.objects[n] for n in args()[2:]] or [o for o in bpy.data.objects if o.type == 'MESH']
S = 600
img = np.ones((S * len(objs), S * 2, 4), np.float32)
for i, o in enumerate(objs):
    co = np.empty(len(o.data.vertices) * 3, np.float32)
    o.data.vertices.foreach_get("co", co)
    M = np.array(o.matrix_world)
    P = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    lo, hi = P.min(0), P.max(0)
    sc = (S - 20) / (hi - lo).max()
    for k, ax in enumerate((0, 1)):
        x = ((P[:, ax] - lo[ax]) * sc + 10 + k * S).astype(int)
        y = ((P[:, 2] - lo[2]) * sc + 10 + i * S).astype(int)
        img[np.clip(y, 0, S * len(objs) - 1), np.clip(x, 0, S * 2 - 1)] = (0, 0, 0, 1)
    print("PLOT", i, "(from the bottom)", o.name, "lo", lo.round(2), "hi", hi.round(2))
im = bpy.data.images.new("p", S * 2, S * len(objs), alpha=True)
im.pixels.foreach_set(img.ravel())
im.filepath_raw = os.path.join(W, "screens", args()[1])
im.file_format = 'PNG'
im.save()
