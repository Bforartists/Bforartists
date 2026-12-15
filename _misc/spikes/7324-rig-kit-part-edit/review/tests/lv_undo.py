# SPDX-License-Identifier: GPL-2.0-or-later
"""Review live test 2: Part Edit entered from Edit Mode (which mode is the artist in after Done), Enter is Done, Mark as Part (header click), then the file's Ctrl+Z and
Ctrl+Shift+Z across Mark as Part: the asset, the contract, the shelf tile and the kit's registries.  -- <backend> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import rv_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_p as LP
import bpy
from bfa_rigging import partedit as P, contract as C, drop
sy = LP.sy


def snap(rig_name, label):
    ob = bpy.data.objects.get(rig_name) or next((o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith("Neck")), None)
    shot = L.screenshot(label)
    return dict(object=ob.name if ob else None, asset=bool(ob and ob.asset_data), contract=bool(ob and C.has(ob)), registered=sorted(k for k in C.REG if k.startswith("neck")),
                shelf_yellow=LP.colour_in_shelf(shot, (255, 210, 50)), mode=bpy.context.mode)


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    rig = bpy.data.objects["rv_neck"]
    L.set_selected([rig])
    pts = [rig.matrix_world @ b.head_local for b in rig.data.bones] + [rig.matrix_world @ b.tail_local for b in rig.data.bones]
    yield from LP.frame_points(pts, 300, (470, 430))
    with L.override():
        bpy.ops.object.mode_set(mode='EDIT')
    yield L.sleep(0.5)
    mode_before = bpy.context.mode
    with L.override():
        bpy.ops.bfa_rig.part_make()
    yield L.sleep(0.6)
    L.check("Make Part from Edit Mode opens Part Edit", P.active(), mode_before=mode_before, mode_now=bpy.context.mode)
    L.screenshot("01_from_edit_mode")
    # kind other, plug into a head root (the guess called the neck a spine): set in the session as the popover would
    P.PE["c"]["kind"] = "other"; P.PE["c"]["plug"] = dict(joint=P.view()["joints"][0]["id"], accepts=["head_root"]); P.PE["c"]["name"] = P.PE["c"]["label"] = "Neck"
    P.sync_props()
    yield from LP.key('RET', 600, sy(400))
    L.check("Enter is Done; the artist is back in the mode he came from", not P.active() and bpy.context.mode == mode_before, mode_after=bpy.context.mode, mode_before=mode_before)
    if bpy.context.mode != 'OBJECT':
        with L.override():
            bpy.ops.object.mode_set(mode='OBJECT')
        yield L.sleep(0.3)
    with L.override():
        bpy.ops.bfa_rig.part_edit()
    yield L.sleep(0.6)
    s0 = snap("rv_neck", "02_before_mark")
    yield from LP.click((586, sy(67)), settle=1.5)
    yield L.sleep(0.6)
    s1 = snap("Neck", "03_marked")
    L.check("Mark as Part (header click): asset, contract, tile", s1["asset"] and s1["contract"] and s1["shelf_yellow"] > s0["shelf_yellow"] + 20, before=s0, after=s1)
    yield from LP.key('Z', 600, sy(400), ctrl=True)
    yield L.sleep(1.0)
    s2 = snap("Neck", "04_after_ctrl_z")
    L.OUT["after_undo"] = s2
    L.check("Ctrl+Z after Mark as Part takes the asset and its tile away", not s2["asset"] and s2["shelf_yellow"] <= s0["shelf_yellow"] + 5, after_undo=s2)
    L.check("Ctrl+Z after Mark as Part: the kit still lists the part (registries are Python state, not undone)", bool(s2["registered"]), registered=s2["registered"])
    yield from LP.key('Z', 600, sy(400), ctrl=True, shift=True)
    yield L.sleep(1.0)
    s3 = snap("Neck", "05_after_redo")
    L.check("Ctrl+Shift+Z brings the part back", s3["asset"] and s3["shelf_yellow"] > s0["shelf_yellow"] + 20, after_redo=s3)


L.run(test, limit=150.0)
