# SPDX-License-Identifier: GPL-2.0-or-later
"""Compares the OpenGL and Vulkan screenshots of the live tests inside the viewport box: green-tinted pixel counts and pixels that differ by more than 40."""
import sys, os, glob, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import numpy as np
SC = os.path.join(W, "screens")
box = (140, 150, 860, 670)


def load(p):
    img = bpy.data.images.load(p, check_existing=False)
    w, h = img.size
    a = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1, :, :3] * 255.0
    bpy.data.images.remove(img)
    return a[box[1]:box[3], box[0]:box[2]]


rows = []
for po in sorted(glob.glob(os.path.join(SC, "*_opengl_*mid*.png")) + glob.glob(os.path.join(SC, "l4_opengl_[abcef]_*.png")) + glob.glob(os.path.join(SC, "l5_opengl_0[13]_*.png")) + glob.glob(os.path.join(SC, "l7_opengl_01_*.png"))):
    pv = po.replace("_opengl_", "_vulkan_")
    if not os.path.exists(pv):
        continue
    a, b = load(po), load(pv)
    g = lambda x: int(((x[..., 1] - x[..., 0] > 50) & (x[..., 1] - x[..., 2] > 30)).sum())
    d = np.abs(a - b).max(axis=2)
    rows.append(dict(shot=os.path.basename(po).replace("_opengl", ""), green_opengl=g(a), green_vulkan=g(b), pixels_differing_over_40=int((d > 40).sum()), of=int(d.size)))
    print("CMP", json.dumps(rows[-1]))
write_json("compare_backends.json", rows)
