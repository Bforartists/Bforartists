# SPDX-License-Identifier: GPL-2.0-or-later
"""E0 (headless, #7382): the drop in Armature Edit Mode through the release path (make_state + build_from_state).
 -- <subject light|female> : Add > Armature Assets (the operator), then the Arm on the left upper arm of the body.
Checks: the build goes INTO the armature being edited, ends in Edit Mode with the new bones selected, the starter bone is gone when untouched and kept when it was moved,
the mesh follows the new bones, and the number of bones and joint errors against the reference joints."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
import intree_swap
intree_swap.swap(quiet=True)
from bfa_rigging import entry

subject = args()[0] if args() else "light"
moved_starter = len(args()) > 1 and args()[1] == "moved"
S = SUBJECTS[subject]
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", S["blend"]))
bfa_rigging.register()
defn = definition()
body = bpy.data.objects[S["obj"]]
R = refs(subject, body)["L"]
res = dict(subject=subject, moved_starter=moved_starter)
bpy.ops.bfa_rig.armature_assets_add()
rig = bpy.context.object
res["after_add"] = dict(mode=bpy.context.mode, rig=rig.name, bones=[b.name for b in rig.data.edit_bones], starter_tag=entry.STARTER_KEY in rig.data, deform=[b.use_deform for b in rig.data.edit_bones])
if moved_starter:
    rig.data.edit_bones["Bone"].head.x += 0.05
view = HV.MatView("front", body.matrix_world @ Vector((0, 0, 0.9)), False)
J = R
pt = (J["shoulder"] + J["elbow"]) / 2
o, d = view.ray_at(view.project(pt))
dg = bpy.context.evaluated_depsgraph_get()
st = drop.make_state(dg, bpy.context.scene, defn, "arm", o, d, sockets=[])
res["state"] = dict(kind=st["kind"], guess=(st.get("guess") or {}).get("kind"), needs_adjust=st.get("needs_adjust"), reason=st.get("reason"))
st["attach"] = None
rep = drop.build_from_state(bpy.context, st, defn)
res["mode_after"] = bpy.context.mode
res["rig_after"] = bpy.context.object.name
res["armature_objects"] = [o.name for o in bpy.data.objects if o.type == 'ARMATURE']
sel = sorted(b.name for b in rig.data.edit_bones if b.select)
res["selected_new_bones"] = len(sel)
res["all_new_selected"] = set(sel) == set(rep["bones"]) or set(rep["bones"]) <= set(sel)
res["bones_total"] = len(rig.data.edit_bones)
res["starter_present"] = "Bone" in rig.data.edit_bones
res["starter_removed_report"] = rep.get("starter_removed")
res["starter_tag_left"] = entry.STARTER_KEY in rig.data
res["bind"] = (rep.get("bind") or {}).get("mode")
suf = rep["suffix"]
bpy.ops.object.mode_set(mode='OBJECT')
M = rig.matrix_world
res["joint_err_mm"] = {k: round((M @ rig.data.bones[n + suf].head_local - R[k]).length * 1000, 1) for k, n in zip(("shoulder", "elbow", "wrist"), ("DEF-upper_arm", "DEF-forearm", "DEF-hand"))}
res["mesh_modifier"] = [m.type for m in body.modifiers]
res["mesh_parent"] = body.parent.name if body.parent else None
res["validate"] = validate(rig)["errors"]
write_json("e0_edit_%s%s.json" % (subject, "_moved" if moved_starter else ""), res)
print("E0", json.dumps(res, default=str)[:3000])

# pose check: the IK hand moves, the mesh follows
from mathutils import Matrix
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')
ik = rig.pose.bones["ik_hand" + suf]
def coords():
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg)
    me = ev.to_mesh()
    co = [v.co.copy() for v in me.vertices]
    ev.to_mesh_clear()
    return co
c0 = coords()
h0 = rig.pose.bones["DEF-hand" + suf].head.copy()
M0 = ik.matrix.copy()
ik.matrix = Matrix.Translation((-0.2, 0.0, -0.25)) @ M0
rig.update_tag(); bpy.context.view_layer.update()
print('ik', ik.name, list(ik.location), [c.type for c in ik.constraints])
c1 = coords()
pose = dict(mesh_max_move_m=round(max((a - b).length for a, b in zip(c0, c1)), 3), deform_hand_move_m=round((rig.pose.bones["DEF-hand" + suf].head - h0).length, 3), ik_move=round((ik.matrix.translation - M0.translation).length, 3),
            constraints=[(c.type, round(c.influence, 2), c.mute) for c in rig.pose.bones["DEF-hand" + suf].constraints], pose_position=rig.data.pose_position,
            props={k: rig.pose.bones[b.name][k] for b in rig.pose.bones for k in b.keys() if k.lower().startswith(("ik", "fk"))})
print("POSE", json.dumps(pose, default=str))
