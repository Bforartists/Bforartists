# SPDX-License-Identifier: GPL-2.0-or-later
"""Review 2, item 9 in a window: drop a leg, Enter, lift the foot, Edit Mode, Flip Bend, Enter: pictures, then Ctrl+Z and redo"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_boot
import live_lib as L, live_e as E, live_t_common as T
import bpy, math
import numpy as np
from mathutils import Vector
from bfa_rigging import adjust as A, tool
def pts(b):
    ev = b.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); P = np.array([tuple(ev.matrix_world @ v.co) for v in me.vertices]); ev.to_mesh_clear(); return P
def lift(rig, on=True):
    f = rig.pose.bones["ik_foot.L"]; f.location = f.bone.matrix_local.to_3x3().inverted() @ Vector((0, -0.05, 0.28)) if on else (0, 0, 0); bpy.context.view_layer.update()
def test():
    yield L.sleep(1.0); yield from E.escape_splash()
    b = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices)); b.location.x = 0; bpy.context.view_layer.update(); bpy.context.scene.cursor.location = (0, 0, 0); H = b.dimensions.z; name = b.name; base = pts(b)
    yield from L.frame_on([b], height_px=430, centre_px=(520, 460), rot=(math.radians(80), 0, math.radians(50))) if False else L.frame_on([b], height_px=430, centre_px=(520, 460))
    with L.override(): bpy.ops.bfa_rig.armature_assets_add()
    yield L.sleep(1.2); bpy.context.edit_object.data.use_mirror_x = True
    yield from T.drop_tile("leg", T.rpos(Vector((0.06 * H, 0, 0.30 * H)))); yield L.sleep(1.0)
    yield from E.key('RET', 800, 300); yield L.sleep(2.0)
    L.check("built, still Edit Mode", bpy.context.mode == 'EDIT_ARMATURE')          # BFA #7405: this set enters Pose Mode itself to look
    with L.override(): bpy.ops.object.mode_set(mode='POSE')
    yield L.sleep(0.6); rig = bpy.context.object; lift(rig); yield L.sleep(0.4); L.screenshot("1_first_posed")
    yield from E.key('TAB', 800, 300); yield L.sleep(1.2)
    if bpy.context.mode != 'EDIT_ARMATURE':
        with L.override(): bpy.ops.object.mode_set(mode='EDIT')
        yield L.sleep(1.0)
    with L.override(): bpy.ops.wm.tool_set_by_id(name=tool.TOOL_ID)
    yield L.sleep(0.6); p = next(x for x in A.parts() if x["side"] == "L"); A.select(p["uid"])
    with L.override(): bpy.ops.bfa_rig.adjust_flip_bend()
    yield L.sleep(0.6); L.screenshot("2_flipped")
    yield from E.key('RET', 800, 300); yield L.sleep(2.0)
    rig = bpy.context.object; b = bpy.data.objects[name]; d = float(np.linalg.norm(pts(b) - base, axis=1).max()) * 1000
    # by the add-on's design a Build of moved handles alone stays in Edit Mode (only a Build of new assets ends in Pose Mode); this test first expected Pose Mode here
    L.check("second Build: still Edit Mode, the mesh as it was", bpy.context.mode == 'EDIT_ARMATURE' and d < 0.01, mm=round(d, 3), mode=bpy.context.mode); L.screenshot("3_second_rest")
    poles = {x.name: round(c.pole_angle, 4) for x in rig.pose.bones for c in x.constraints if c.type == 'IK'}; heads = {x.name: tuple(x.head_local) for x in rig.data.bones}
    yield from E.key('Z', 800, 300, ctrl=True); yield L.sleep(2.0)
    rig = bpy.context.edit_object or bpy.context.object; f = rig.pose.bones["ik_foot.L"].location.length; ps = [(x["label"], x["kind"]) for x in A.parts()]
    L.check("Ctrl+Z: back in Edit Mode, the old bend, the old pose kept", bpy.context.mode == 'EDIT_ARMATURE' and f > 0.1, mode=bpy.context.mode, pose=round(f, 3), parts=ps)
    yield from E.key('Z', 800, 300, ctrl=True, shift=True); yield L.sleep(2.0)
    rig = bpy.context.object; b = bpy.data.objects[name]; same = all((Vector(heads[x.name]) - x.head_local).length < 1e-5 for x in rig.data.bones) and all(abs(c.pole_angle - poles[x.name]) < 1e-3 for x in rig.pose.bones for c in x.constraints if c.type == 'IK')
    d = float(np.linalg.norm(pts(b) - base, axis=1).max()) * 1000; L.check("redo: the second Build again", same and d < 0.01, mm=round(d, 3), mode=bpy.context.mode, bones_same=same)
    with L.override(): bpy.ops.object.mode_set(mode='POSE')
    # Edit Mode shows every mesh at rest, so only here, in Pose Mode and before anything is touched, is a twisted leg seen
    yield L.sleep(0.6); d = float(np.linalg.norm(pts(b) - base, axis=1).max()) * 1000; L.check("Pose Mode, nothing touched: the mesh as it was", d < 0.05, mm=round(d, 3)); L.screenshot("5_second_pose_mode")
    lift(rig); yield L.sleep(0.6); L.check("posed after it: the skin moves, no vertex left behind", 100 < float(np.linalg.norm(pts(b) - base, axis=1).max()) * 1000 < 700, mode=bpy.context.mode); L.screenshot("4_second_posed")
    P = rig.pose.bones; hip, knee, ankle = P["DEF-thigh.L"].head, P["DEF-shin.L"].head, P["DEF-foot.L"].head; ax = (ankle - hip).normalized(); k = (knee - hip) - ax * (knee - hip).dot(ax)
    B = rig.data.bones; h0, k0, a0 = (B[n].head_local for n in ("DEF-thigh.L", "DEF-shin.L", "DEF-foot.L")); ax0 = (a0 - h0).normalized(); r = (k0 - h0) - ax0 * (k0 - h0).dot(ax0)
    q = ax0.rotation_difference(ax); off = math.degrees((q @ r).angle(k)); L.check("the knee bends to its new side", off < 15, off_side=round(off, 1))
L.run(test)
