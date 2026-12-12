# SPDX-License-Identifier: GPL-2.0-or-later
"""L4: wheel (variant) and F (flip root) during a live drag, Esc, release over the shelf, release over the sidebar: nothing built, nothing left behind.
Light biped, front view, cursor on the left upper arm."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from mathutils import Vector
from bfa_rigging import drop


def snapshot():
    return dict(objects=sorted(o.name for o in bpy.data.objects), armatures=sorted(a.name for a in bpy.data.armatures), texts=len(bpy.data.texts),
                handles=len(drop._session_handles), state=drop._preview["state"].get("kind"))


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    body = bpy.data.objects["BIPED Light"]
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    ref = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    J = {k: body.matrix_world @ Vector(v) for k, v in ref["L"].items() if v}
    aim = J["shoulder"] * 0.5 + J["elbow"] * 0.5
    yield from L.frame_on([body], 'FRONT')
    pt = L.view_to_window(aim)
    p0 = L.shelf_item_pos(0)
    before = snapshot()
    L.OUT["before"] = before

    def root_joint():
        t = drop._preview["state"].get("tube") or {}
        return [round(c, 3) for c in t["joints"][0][1]] if t.get("joints") else None

    def tip_joint():
        t = drop._preview["state"].get("tube") or {}
        return [round(c, 3) for c in t["joints"][-1][1]] if t.get("joints") else None

    # 1. drag, screenshot A; wheel; screenshot B; F; screenshot C; Esc
    yield from L.drag_to(p0, pt, steps=12)
    A = dict(variant=wm.bfa_rig_variant, joints=len((drop._preview["state"].get("tube") or {}).get("joints", [])), root=root_joint(), tip=tip_joint())
    L.screenshot("a_arm")
    L.send('WHEELUPMOUSE', 'PRESS', *pt)
    yield L.sleep(0.6)
    B = dict(variant=wm.bfa_rig_variant, joints=len((drop._preview["state"].get("tube") or {}).get("joints", [])), root=root_joint(), tip=tip_joint())
    L.screenshot("b_wheel_chain2")
    L.check("wheel changed the variant", B["variant"] != A["variant"] and B["joints"] != A["joints"], A=A, B=B)
    L.send('F', 'PRESS', *pt)
    L.send('F', 'RELEASE', *pt)
    yield L.sleep(0.6)
    C = dict(variant=wm.bfa_rig_variant, flip=wm.bfa_rig_flip_root, joints=len((drop._preview["state"].get("tube") or {}).get("joints", [])), root=root_joint(), tip=tip_joint())
    L.screenshot("c_flip")
    L.check("F flipped the root end", C["flip"] and C["root"] == B["tip"] or (C["flip"] and C["root"] != B["root"]), B=B, C=C)
    L.send('ESC', 'PRESS', *pt)
    L.send('ESC', 'RELEASE', *pt)
    yield L.sleep(0.8)
    L.screenshot("d_after_esc")
    L.send('LEFTMOUSE', 'RELEASE', *pt)       # the button of the drag is still down in the simulated input: let go
    yield L.sleep(0.5)
    after = snapshot()
    L.check("Esc: nothing built, nothing left", after == before or (after["objects"] == before["objects"] and after["armatures"] == before["armatures"] and after["handles"] == 0), before=before, after=after)
    wm.bfa_rig_variant = 'arm'
    wm.bfa_rig_flip_root = False
    yield L.sleep(0.3)
    # 2. release over the shelf
    n_inv = len(drop.INVOKES)
    yield from L.drag_to(p0, pt, steps=10)
    over_viewport = drop._preview["state"].get("kind")
    L.send('MOUSEMOVE', 'NOTHING', 400, 90)
    yield L.sleep(0.4)
    L.screenshot("e_over_shelf")
    over_shelf = drop._preview["state"].get("kind")
    yield from L.release_at((400, 90))
    after = snapshot()
    L.check("release over the shelf: nothing built", after["objects"] == before["objects"] and after["armatures"] == before["armatures"] and after["handles"] == 0,
            over_viewport=over_viewport, over_shelf=over_shelf, after=after)
    # 3. release over the sidebar
    yield from L.drag_to(p0, pt, steps=10)
    L.send('MOUSEMOVE', 'NOTHING', 960, 420)
    yield L.sleep(0.4)
    L.screenshot("f_over_sidebar")
    yield from L.release_at((960, 420))
    after = snapshot()
    L.check("release over the sidebar: nothing built", after["objects"] == before["objects"] and after["armatures"] == before["armatures"] and after["handles"] == 0, after=after)
    L.OUT["invokes"] = drop.INVOKES
    L.screenshot("g_end")


L.run(test)
