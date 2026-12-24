# SPDX-License-Identifier: GPL-2.0-or-later
"""Probe: scatter pictures (front, side, top) of a mesh, vertices coloured by shell, written as PNG with plain Python. Headless."""
import sys, os, zlib, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import numpy as np

def write_png(path, img):
    h, w, _ = img.shape
    raw = b"".join(b"\x00" + img[y].astype(np.uint8).tobytes() for y in range(h))
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))

blend, name, out = args()[0], args()[1], args()[2]
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", blend))
o = bpy.data.objects[name]
dg = bpy.context.evaluated_depsgraph_get()
ev = o.evaluated_get(dg); me = ev.to_mesh()
nv = len(me.vertices); co = np.empty(nv * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(nv, 3)
ed = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get("vertices", ed); ed = ed.reshape(-1, 2)
lab = np.arange(nv)
for _ in range(3000):
    m = np.minimum(lab[ed[:, 0]], lab[ed[:, 1]]); new = lab.copy(); np.minimum.at(new, ed[:, 0], m); np.minimum.at(new, ed[:, 1], m)
    if np.array_equal(new, lab): break
    lab = new
u, inv = np.unique(lab, return_inverse=True)
pal = np.array([(255, 80, 80), (80, 255, 80), (80, 120, 255), (255, 255, 60), (255, 80, 255), (60, 255, 255), (255, 160, 40), (200, 200, 200)])
col = pal[inv % len(pal)]
W_ = 360
imgs = []
for ax in ((0, 2), (1, 2), (0, 1)):      # front (x,z), side (y,z), top (x,y)
    p = co[:, list(ax)]
    lo, hi = p.min(axis=0), p.max(axis=0)
    sc = (W_ - 20) / max(hi - lo)
    px = ((p - lo) * sc + 10).astype(int)
    img = np.zeros((W_, W_, 3), np.uint8)
    img[W_ - 1 - px[:, 1], px[:, 0]] = col
    imgs.append(img)
write_png(out, np.concatenate(imgs, axis=1))
print("SCATTER", name, nv, "shells", len(u), "extent_local", (co.max(axis=0) - co.min(axis=0)).round(3).tolist())
