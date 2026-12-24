# SPDX-License-Identifier: GPL-2.0-or-later
"""A10 (live): a second drop on an already rigged robot arm. Build the first part with parenting (28 pieces on bones); drag Arm onto the hand: the adjust mode opens, the pieces already
rigged are left out by default and the header says so; nothing of the first rig is taken. -- <backend> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from mathutils import Vector
from bfa_rigging import drop, adjust as A, guess as G

BUILD_BTN = (880, 707)          # #7382: the confirm buttons are in the tool settings bar now


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    pieces = [o for o in bpy.data.collections["NoRig-Arm-RobotParts"].objects if o.type == 'MESH']
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    yield from L.frame_on(pieces, 'FRONT', height_px=470, centre_px=(520, 390))
    lo, hi = G._bbox(bpy.data.objects["Rotator_Prosthetic_Mat_0"])
    yield from L.drag_part("arm", L.view_to_window((lo + hi) / 2))
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
    yield L.sleep(0.4)
    yield from L.release_and_wait()
    yield L.sleep(0.6)
    L.check("first drop opened the adjust mode", A.active() and A.ADJ.get("rigged", 0) == 0, rigged=A.ADJ.get("rigged"))
    bx, by = BUILD_BTN
    L.send('MOUSEMOVE', 'NOTHING', bx, by); yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'PRESS', bx, by); yield L.sleep(0.1); L.send('LEFTMOUSE', 'RELEASE', bx, by)
    yield L.until(lambda: not A.active(), 8.0)
    yield L.sleep(0.8)
    rig1 = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    on_rig = sorted(o.name for o in pieces if A.is_rigged(o))
    L.check("the first build parented the pieces to the first rig", len(rig1) == 1 and len(on_rig) == 28, rigs=len(rig1), pieces=len(on_rig))
    lo, hi = G._bbox(bpy.data.objects["Hand_Prosthetic_Mat_0"])
    yield from L.drag_part("arm", L.view_to_window((lo + hi) / 2))
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
    yield L.sleep(0.5)
    st = L.state()
    L.OUT["second_state"] = dict(kind=st.get("kind"), guess=(st.get("guess") or {}).get("kind"), targets=len(st.get("targets") or []), text=(st.get("guess") or {}).get("text"))
    yield from L.release_and_wait()
    yield L.sleep(0.8)
    L.check("second drop opened the adjust mode", A.active(), title=A.ADJ.get("title"))
    L.OUT["rigged"] = A.ADJ.get("rigged")
    L.check("the pieces already rigged are left out by default and counted", A.ADJ.get("rigged", 0) > 0 and not any(A.ADJ["objs"].values()) and not bpy.context.window_manager.bfa_rig_adj_parent, rigged=A.ADJ.get("rigged"), taken=sum(1 for v in A.ADJ["objs"].values() if v))
    L.screenshot("01_second_drop_adjust")
    # Build: nothing of the first rig is taken
    with L.override():
        bpy.ops.bfa_rig.adjust_apply()
    yield L.sleep(1.0)
    rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    first = [o for o in pieces if o.parent is not None and o.parent in rig1] if rig1 else []
    taken = [o.name for o in pieces if o.parent is not None and o.parent.type == 'ARMATURE' and o.parent not in rig1]
    L.check("Build made bones and took no piece from the first rig", len(rigs) == 2 and not taken, rigs=len(rigs), taken=taken[:5])
    L.screenshot("02_second_built")

L.run(test, limit=120.0)
