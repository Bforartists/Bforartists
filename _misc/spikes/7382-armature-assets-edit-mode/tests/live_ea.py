# SPDX-License-Identifier: GPL-2.0-or-later
"""E8 (live, #7382): a drop inside Armature Edit Mode that opens adjust mode (the robot arm of separate pieces). Esc: nothing built, Edit Mode stays. Again, Enter: built, Edit Mode,
new bones selected, one Ctrl+Z takes it out. -- <backend> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_e as E
import bpy
from mathutils import Vector
from bfa_rigging import adjust as A, guess as G


def bones():
    ob = bpy.context.object
    return sorted(b.name for b in ob.data.edit_bones) if bpy.context.mode == 'EDIT_ARMATURE' else None


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    col = bpy.data.collections["NoRig-Arm-RobotParts"]
    pieces = [o for o in col.objects if o.type == 'MESH']
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    yield from L.frame_on(pieces, 'FRONT', height_px=430, centre_px=(520, 390))
    yield from E.add_armature_assets()
    yield L.sleep(0.8)
    before = bones()
    lo, hi = G._bbox(bpy.data.objects["Rotator_Prosthetic_Mat_0"])
    aim = L.view_to_window((lo + hi) / 2)
    for k, confirm in enumerate(("ESC", "RET")):
        yield from L.drag_part("arm", aim)
        yield L.sleep(1.0)
        L.screenshot("%d_mid_drag" % k)
        yield from L.release_at(aim)
        yield L.sleep(1.5)
        L.check("the drop opens adjust, in Edit Mode", A.active() and bpy.context.mode == 'EDIT_ARMATURE', adjust=A.active(), mode=bpy.context.mode, guess=(L.state().get("guess") or {}).get("kind"))
        if not A.active():
            return
        L.screenshot("%d_adjust" % k)
        yield from E.key(confirm, int(aim[0]) + 150, int(aim[1]))
        yield L.sleep(2.0)
        now = bones()
        L.screenshot("%d_after_%s" % (k, confirm.lower()))
        if confirm == "ESC":
            L.check("Esc: nothing built, Edit Mode and the starter bone stay", not A.active() and bpy.context.mode == 'EDIT_ARMATURE' and now == before, mode=bpy.context.mode, bones=now)
        else:
            sel = [b.name for b in bpy.context.object.data.edit_bones if b.select] if now else []
            L.check("Enter: built into this armature, Edit Mode, new bones selected", not A.active() and bpy.context.mode == 'EDIT_ARMATURE' and now and len(now) > 3 and "Bone" not in now and len(sel) >= len(now) - 1,
                    mode=bpy.context.mode, bones=len(now or []), selected=len(sel), armatures=len([o for o in bpy.data.objects if o.type == 'ARMATURE']))
    yield from E.key('Z', 700, 500, ctrl=True)
    yield L.sleep(1.0)
    L.screenshot("2_undone")
    L.check("one Ctrl+Z takes it out again", bpy.context.mode == 'EDIT_ARMATURE' and bones() == before and not A.active(), mode=bpy.context.mode, bones=bones(), adjust=A.active())


L.run(test)
