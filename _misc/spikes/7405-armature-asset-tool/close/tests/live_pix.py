# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: helpers of the live sets that measure by pixels."""
import os
import bpy
import numpy as np
from mathutils import Vector
import live_lib as L


def limb_point(body, x, z):
    mw = body.matrix_world
    s = [v for v in (mw @ v.co for v in body.data.vertices) if abs(v.x - x) < 0.015 * body.dimensions.z]
    if z is None:
        return Vector((x, (min(v.y for v in s) + max(v.y for v in s)) / 2, (min(v.z for v in s) + max(v.z for v in s)) / 2))
    return Vector((x, 0, z))


def grab():
    """the window's pixels, rows bottom to top"""
    path = os.path.join(L.W, "tmp", "depth.png")
    with L.override():
        bpy.ops.screen.screenshot(filepath=path)
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    os.remove(path)
    return a.reshape(h, w, 4)[..., :3]
