# SPDX-License-Identifier: GPL-2.0-or-later
"""Second check: a hook that raises: the header must look like the unchanged script's and go on.  -- <backend> <tag> <ui scale>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "live_hdr.py")).read().split("def test():")[0])
N = [0]


def bad(layout, context):
    N[0] += 1
    raise RuntimeError("hook test")


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    bpy.context.preferences.view.ui_scale = SCALE
    w, a = L.area3d()
    with bpy.context.temp_override(window=w, area=a, region=L.region(a, 'WINDOW')):
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        bpy.ops.object.armature_add()
    yield L.sleep(0.8)
    L.check("unchanged script", intree_swap.swap_back())
    yield L.sleep(0.8)
    stock = yield from shots("hk_stock")
    intree_swap.SWAPPED[0] = False
    L.check("changed script", intree_swap.swap(quiet=True))
    import bl_ui.space_view3d as m
    m.VIEW3D_HT_header.mode_hooks.append(bad)
    yield L.sleep(0.8)
    got = yield from shots("hk_bad")
    for md in ('OBJECT', 'EDIT', 'POSE'):
        n, box = diff(stock[md][0], got[md][0])
        L.check("header %s with a raising hook = unchanged" % md, n == 0 and N[0] > 0, different=n, box=box, calls=N[0])


L.run(test)
