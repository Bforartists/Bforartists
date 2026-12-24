# SPDX-License-Identifier: GPL-2.0-or-later
"""H (live, #7382 fix round): a hook of the interface script that raises must leave the header and the mode list whole. Raising hooks are put FIRST in all three hook lists, with
the add-on on and then with the kit's hooks taken out (only raising ones): header picture, mode list and pie each time; each traceback printed once. -- <backend> <tag>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_e as E
import bpy
import numpy as np
import bl_ui.space_view3d as sv

CALLS = dict(label=0, overlay=0, draw=0)


def bad(name):
    def fn(*args):
        CALLS[name] += 1
        raise RuntimeError("test hook that raises: " + name)
    return fn


def lists():
    return (("label", sv.VIEW3D_MT_object_mode.label_hooks), ("overlay", sv.VIEW3D_HT_header.overlay_hooks), ("draw", sv.VIEW3D_MT_object_mode.draw_hooks))


def redraw():
    for r in L.area3d()[1].regions:
        r.tag_redraw()


def pictures(tag):
    L.send('MOUSEMOVE', 'NOTHING', 600, 500)
    redraw()
    yield L.sleep(0.8)
    a = L._load_rgb(L.screenshot(tag + "_1view"))
    yield from E.click((63, 733), settle=0.9)
    L.send('MOUSEMOVE', 'NOTHING', 600, 400)
    yield L.sleep(0.5)
    b = L._load_rgb(L.screenshot(tag + "_2menu"))
    yield from E.key('ESC', 600, 400)
    with L.override():
        bpy.ops.wm.call_menu_pie('INVOKE_DEFAULT', name="VIEW3D_MT_object_mode_pie")
    yield L.sleep(0.9)
    L.screenshot(tag + "_3pie")
    yield from E.key('ESC', 600, 400)
    yield L.sleep(0.4)
    return a, b


def same(a, b):
    return int((np.abs(a.astype(int) - b.astype(int)).max(axis=2) > 2).sum()) if a.shape == b.shape else -1


def test():
    yield L.sleep(2.0)
    yield from E.escape_splash()
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    L.set_selected([rig])
    yield from L.frame_on([rig], 'FRONT', height_px=200)
    saved = {n: list(lst) for n, lst in lists()}
    L.check("the add-on fills the three lists", all(saved.values()), n={n: len(v) for n, v in saved.items()})
    with L.override():
        bpy.ops.object.mode_set(mode='EDIT')
    good = yield from pictures("A_addon_on")
    for n, lst in lists():
        lst.insert(0, bad(n))
    hurt = yield from pictures("B_raising_first")
    L.check("add-on on, a raising hook first in each list: header picture unchanged", same(good[0], hurt[0]) == 0, pixels=same(good[0], hurt[0]))
    L.check("add-on on: mode list unchanged, the kit's entry still there", same(good[1], hurt[1]) == 0, pixels=same(good[1], hurt[1]))
    L.check("every raising hook was called", all(CALLS.values()), calls=dict(CALLS))
    for n, lst in lists():          # nothing but hooks that raise
        lst[:] = [lst[0]]
    only = yield from pictures("C_only_raising")
    L.check("only raising hooks: header and mode list are drawn", same(only[0], good[0]) < 0.02 * only[0].shape[0] * only[0].shape[1], pixels_from_addon_on=same(only[0], good[0]))
    for n, lst in lists():
        lst[:] = saved[n]
    back = yield from pictures("D_restored")
    L.check("hooks restored: the pictures of the start", same(back[0], good[0]) == 0, pixels=same(back[0], good[0]))
    L.OUT["calls"] = dict(CALLS)


L.run(test, limit=120)
