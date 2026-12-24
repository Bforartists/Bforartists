# SPDX-License-Identifier: GPL-2.0-or-later
"""A1 headless: drop Arm on the robot arm through the release path (make_state -> build_from_state with opts): the tree guess, the bones, 28 pieces parented, the pieces
follow rigidly when the elbow and wrist controls are posed, remove_last_built restores the parents. -- [variant]"""
import sys, os, json, time, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "arms_test.blend"))
drop.register(); ops.register()
defn = definition()
res = {}
col = bpy.data.collections["NoRig-Arm-RobotParts"]
pieces = [o for o in col.objects if o.type == 'MESH']
res["pieces"] = len(pieces)
for o in bpy.context.view_layer.objects:
    o.select_set(False)
before = {o.name: (o.parent.name if o.parent else None, o.parent_type, [list(r) for r in o.matrix_world]) for o in pieces}
def vhash(o):
    import numpy as np
    n = len(o.data.vertices); a = np.empty(n * 3, np.float32); o.data.vertices.foreach_get("co", a)
    return hashlib.md5(a.tobytes()).hexdigest()
coords_before = {o.name: vhash(o) for o in pieces}
plate = bpy.data.objects["Plate_Prosthetic_Mat_0"]
focus = plate.matrix_world @ Vector((0, 0, 0))
lo, hi = guess_bb = None, None
from bfa_rigging import guess as G
lo, hi = G._bbox(plate)
c = (lo + hi) / 2
view = HV.MatView("front", c, True, dist=6.0)
dg = bpy.context.evaluated_depsgraph_get()
o, d = view.ray_at(view.project(c))
t0 = time.perf_counter()
st = drop.make_state(dg, bpy.context.scene, defn, "arm", o, d)
res["state_ms"] = round((time.perf_counter() - t0) * 1000, 1)
res["state"] = dict(kind=st["kind"], guess=st.get("guess", {}).get("kind"), text=st.get("guess", {}).get("text"), needs_adjust=st.get("needs_adjust"), targets=len(st.get("targets") or []), target=st.get("target"))
print("STATE", res["state"])
J = {n: p for n, p, _s in st["tube"]["joints"]}
res["joints"] = {n: [round(x, 3) for x in p] for n, p in J.items()}
objs = [bpy.data.objects[n] for n in st["targets"]]
t0 = time.perf_counter()
rep = drop.build_from_state(bpy.context, st, defn, opts=dict(skin=False, parent_objects=objs))
res["build_ms"] = round((time.perf_counter() - t0) * 1000, 1)
rig = bpy.data.objects[rep["armature"]]
res["rig"] = dict(name=rig.name, bones=len(rep["bones"]), deform=len(rep["deform_bones"]), matrix_translation=[round(x, 3) for x in rig.matrix_world.translation], envelopes=rep.get("envelopes"))
res["plan_units"] = rep["parented"]["units"]
res["assigned"] = rep["parented"]["assigned"]
bpy.context.view_layer.update()
parented = [p for p in pieces if p.parent == rig and p.parent_type == 'BONE']
under_rig = []
def has_rig_ancestor(o):
    while o.parent:
        if o.parent == rig: return True
        o = o.parent
    return False
res["pieces_under_rig_chain"] = sum(1 for p in pieces if has_rig_ancestor(p))
res["units"] = len(parented)
# world matrices kept at parenting
worst = 0.0
for p in pieces:
    m0 = Matrix(before[p.name][2])
    worst = max(worst, max(abs(a - b) for r0, r1 in zip(m0, p.matrix_world) for a, b in zip(r0, r1)))
res["parent_keeps_world_matrix_max_abs"] = worst
# pose: FK mode, rotate fk_forearm and fk_hand
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')
pb = rig.pose.bones
SUF = [n for n in pb.keys() if n.startswith("fk_forearm")][0].replace("fk_forearm", "")
pb["ik_hand" + SUF]["ik"] = 0.0
rig.update_tag(); bpy.context.view_layer.update()
rest_world = {p.name: p.matrix_world.copy() for p in pieces}
pbs = {n: pb[n].matrix.copy() for n in ("DEF-upper_arm" + SUF, "DEF-forearm" + SUF, "DEF-hand" + SUF)}
def posed(label, rot):
    for n, e in rot.items():
        pb[n].rotation_mode = 'XYZ'; pb[n].rotation_euler = e
    rig.update_tag(); bpy.context.view_layer.update()
    out = dict(pose=label, moved=0, rigid_max_mm=0.0, static=0, left_behind=[])
    for p in pieces:
        m1 = p.matrix_world
        mv = (m1.translation - rest_world[p.name].translation).length * 1000
        bone = res["assigned"][p.name]
        # expected: the deform bone's own change applied to the piece's rest matrix (rig space)
        b = rig.data.bones[bone]
        D = rig.matrix_world @ pb[bone].matrix @ b.matrix_local.inverted() @ rig.matrix_world.inverted()
        exp = D @ rest_world[p.name]
        err = max(abs(a - c_) for r0, r1 in zip(exp, m1) for a, c_ in zip(r0, r1))
        out["rigid_max_mm"] = max(out["rigid_max_mm"], err * 1000)
        if mv > 1.0:
            out["moved"] += 1
        else:
            out["static"] += 1
        bm = (rig.matrix_world @ pb[bone].matrix @ b.matrix_local.inverted() @ rig.matrix_world.inverted())
        if (bm.translation.length * 1000 > 1.0 or abs(bm.to_quaternion().angle) > 1e-3) and mv <= 1.0:
            out["left_behind"].append(p.name)
    return out
res["pose_elbow"] = posed("elbow 40deg", {"fk_forearm" + SUF: (0.7, 0, 0)})
for n in list(pb.keys()):
    pb[n].rotation_euler = (0, 0, 0)
rig.update_tag(); bpy.context.view_layer.update()
res["pose_wrist"] = posed("wrist 50deg", {"fk_hand" + SUF: (0.0, 0.9, 0.0)})
for n in list(pb.keys()):
    pb[n].rotation_euler = (0, 0, 0)
rig.update_tag(); bpy.context.view_layer.update()
res["pose_both"] = posed("elbow+wrist", {"fk_forearm" + SUF: (0.6, 0, 0.3), "fk_hand" + SUF: (0.0, 0.7, 0.0)})
for n in list(pb.keys()):
    pb[n].rotation_euler = (0, 0, 0)
bpy.ops.object.mode_set(mode='OBJECT')
coords_after = {o.name: vhash(o) for o in pieces}
res["piece_vertex_data_changed"] = sum(1 for k in coords_before if coords_before[k] != coords_after[k])
# remove
msg = drop.remove_last_built()
res["remove"] = msg
bpy.context.view_layer.update()
bad = 0
worst = 0.0
for p in pieces:
    par = (p.parent.name if p.parent else None, p.parent_type)
    if par != before[p.name][:2]:
        bad += 1
    m0 = Matrix(before[p.name][2])
    worst = max(worst, max(abs(a - b) for r0, r1 in zip(m0, p.matrix_world) for a, b in zip(r0, r1)))
res["after_remove"] = dict(parents_differ=bad, world_matrix_max_abs=worst, armature_left=[o.name for o in bpy.data.objects if o.type == 'ARMATURE'])
print(json.dumps(res, indent=1, default=str)[:4000])
write_json("a1_robot_headless.json", res)
