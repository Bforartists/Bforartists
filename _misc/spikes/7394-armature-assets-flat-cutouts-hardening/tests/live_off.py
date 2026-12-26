# SPDX-License-Identifier: GPL-2.0-or-later
"""The 3D View header with the add-on never on and switched on then off again, in Object, Edit and Pose Mode: the same pixels. -- <backend> <tag>
The add-on is not enabled by the usual start-up file; the changed interface script is swapped in first, as in the hands-on window."""
import sys, os
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import live_lib as L
import live_e as E
import intree_swap
import bpy
import numpy as np

intree_swap.swap(quiet=True)
import bfa_rigging


def grab(name):
    w, a = L.area3d()
    for r in a.regions:
        r.tag_redraw()
    yield L.sleep(0.8)
    p = L.screenshot(name)
    img = bpy.data.images.load(p)
    W, H = img.size
    px = np.empty(W * H * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    r = L.region(a, 'HEADER')
    return px.reshape(H, W, 4)[r.y:r.y + r.height, r.x:r.x + r.width].copy()


def mode(m):
    w, a = L.area3d()
    with bpy.context.temp_override(window=w, area=a, region=L.region(a, 'WINDOW')):
        bpy.ops.object.mode_set(mode=m)


def shots(tag):
    out = {}
    for m in ('OBJECT', 'EDIT', 'POSE'):
        mode(m)
        yield L.sleep(0.4)
        out[m] = yield from grab(tag + "_" + m)
    mode('OBJECT')
    return out


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    w, a = L.area3d()
    with bpy.context.temp_override(window=w, area=a, region=L.region(a, 'WINDOW')):
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        bpy.ops.object.armature_add()
    L.send('MOUSEMOVE', 'NOTHING', 5, 5)
    yield L.sleep(0.5)
    never = yield from shots("never")
    bfa_rigging.register()
    yield L.sleep(1.0)
    bfa_rigging.unregister()
    yield L.sleep(0.5)
    after = yield from shots("after")
    bfa_rigging.register(); bfa_rigging.unregister(); bfa_rigging.register(); bfa_rigging.unregister()
    yield L.sleep(0.5)
    twice = yield from shots("twice")
    for m in never:
        for name, other in (("on and off", after), ("twice more", twice)):
            d = int((np.abs(never[m] - other[m]).max(axis=2) > 0.001).sum()) if never[m].shape == other[m].shape else -1
            L.check("header %s: %s is pixel identical" % (m, name), d == 0, different_pixels=d, size=list(never[m].shape[:2]))


L.run(test)
