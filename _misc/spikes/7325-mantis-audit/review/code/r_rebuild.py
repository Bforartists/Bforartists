# SPDX-License-Identifier: GPL-3.0-or-later
# Review of #7325, item 3: what a Mantis rebuild (executing the graph again into the armature it built) keeps and loses, read on the
# data, without the bridge's own restore code. Also: two graphs naming one armature; a bone parented to an existing armature's bone;
# a graph that fails half way (straight arm).
#   run.sh <core> r_rebuild.py -- <out.json>
import os, sys, json, time, traceback
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
from mathutils import Vector, Matrix
import rboot

OUT = sys.argv[sys.argv.index("--") + 1]
R = {"core": bpy.app.version_string}
rboot.enable()
sys.path.insert(0, os.path.join(rboot.AUDIT, "code"))
import arm_graph

ctx = bpy.context
sc = ctx.scene
tree, _g, _b = arm_graph.build_arm_tree()
arm_graph.execute(tree)
ob = bpy.data.objects["Arm"]
A = ob.data


def fcurves(act):
    out = []
    if act is None:
        return out
    for layer in act.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                out += list(cb.fcurves)
    return out


def capture(frames=(1, 5, 10, 15, 20)):
    r = {}
    for f in frames:
        sc.frame_set(f)
        dg = ctx.evaluated_depsgraph_get()
        ev = ob.evaluated_get(dg)
        r[f] = {pb.name: [list(x) for x in pb.matrix] for pb in ev.pose.bones}
        r[f]["__child__"] = [list(x) for x in bpy.data.objects["HandProp"].matrix_world]
        me = bpy.data.objects["SkinMesh"].evaluated_get(dg).to_mesh()
        r[f]["__mesh__"] = [list(v.co) for v in me.vertices]
        bpy.data.objects["SkinMesh"].evaluated_get(dg).to_mesh_clear()
    sc.frame_set(1)
    return r


def diff(a, b):
    worst, missing = 0.0, set()
    for f in a:
        for k, M in a[f].items():
            if k not in b[f]:
                missing.add(k)
                continue
            if k == "__mesh__":
                worst = max(worst, max(1000 * max(abs(p[i] - q[i]) for i in range(3)) for p, q in zip(M, b[f][k])))
            else:
                worst = max(worst, max(1000 * abs(M[r][3] - b[f][k][r][3]) for r in range(3)))
                worst = max(worst, max(abs(M[r][c] - b[f][k][r][c]) for r in range(3) for c in range(3)) * 1000)   # rotation part, x1000 so it reads like mm per m
    return dict(worst=round(worst, 6), missing=sorted(missing))


# ---- everything an artist or the kit could have put on the rig after the first build
# a skinned mesh
import bmesh
mesh = bpy.data.meshes.new("SkinMesh"); mo = bpy.data.objects.new("SkinMesh", mesh); sc.collection.objects.link(mo)
bm = bmesh.new()
for b in A.bones:
    if b.use_deform:
        bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.04, radius2=0.03, depth=b.length,
                              matrix=Matrix.Translation(b.head_local) @ b.matrix_local.to_3x3().to_4x4() @ Matrix.Translation((0, b.length / 2, 0)) @ Matrix.Rotation(-1.5707963, 4, 'X'))
bm.to_mesh(mesh); bm.free()
for o in ctx.view_layer.objects:
    o.select_set(False)
mo.select_set(True); ob.select_set(True); ctx.view_layer.objects.active = ob
bpy.ops.object.parent_set(type='ARMATURE_AUTO')
# an object parented to a bone (a prop in the hand)
prop = bpy.data.objects.new("HandProp", None); sc.collection.objects.link(prop)
prop.parent = ob; prop.parent_type = 'BONE'; prop.parent_bone = "DEF-hand.L"
ctx.view_layer.update()
prop.matrix_world = Matrix.Translation(ob.matrix_world @ A.bones["DEF-hand.L"].tail_local)
# a widget for a custom shape
wid = bpy.data.objects.new("WGT_circle", None); sc.collection.objects.link(wid)
# a second armature the graph does not name
oa = bpy.data.armatures.new("OtherRig"); oo = bpy.data.objects.new("OtherRig", oa); sc.collection.objects.link(oo)
ctx.view_layer.objects.active = oo
bpy.ops.object.mode_set(mode='EDIT')
e = oa.edit_bones.new("root"); e.head, e.tail = (2, 0, 0), (2, 0, 0.3)
bpy.ops.object.mode_set(mode='OBJECT')
# hand edits on the rig: an extra bone with a constraint and keys, a user constraint, a user driver, ids on Bone data,
# armature-data and bone-collection properties, custom shape, bone display settings, object property
ctx.view_layer.objects.active = ob
bpy.ops.object.mode_set(mode='EDIT')
e = A.edit_bones.new("user_extra"); e.head, e.tail = (0.0, 0.2, 1.4), (0.0, 0.2, 1.5); e.parent = A.edit_bones["fk_upper_arm.L"]
bpy.ops.object.mode_set(mode='OBJECT')
pbs = ob.pose.bones
pbs["user_extra"].constraints.new('COPY_ROTATION').subtarget = "fk_hand.L"
pbs["user_extra"].constraints[-1].target = ob
pbs["fk_forearm.L"].constraints.new('LIMIT_ROTATION').name = "user_limit"
fc = pbs["fk_hand.L"].driver_add("scale", 0); fc.driver.type = 'SCRIPTED'; fc.driver.expression = "1.0 + 0.0 * a"
v = fc.driver.variables.new(); v.name = "a"; v.targets[0].id = ob; v.targets[0].data_path = 'pose.bones["ik_hand.L"]["ik"]'
for n in ("fk_upper_arm.L", "fk_forearm.L", "DEF-forearm.L"):
    A.bones[n]["bfa_rig_id"] = 1000 + len(n)
A["bfa_rig_version"] = 1
ob["user_object_prop"] = 3.0
pbs["fk_forearm.L"]["user_pose_prop"] = 2.0
for c in A.collections_all:
    c["bfa_rig_kind"] = "arm"
user_coll = A.collections.new("UserColl"); user_coll.assign(A.bones["fk_hand.L"])
pbs["fk_forearm.L"].custom_shape = wid
pbs["fk_forearm.L"].custom_shape_scale_xyz = (2.0, 2.0, 2.0)
pbs["fk_forearm.L"].color.palette = 'THEME03'
A.bones["DEF-forearm.L"].bbone_segments = 4
A.bones["DEF-forearm.L"].envelope_distance = 0.3
A.bones["fk_hand.L"].hide = True
pbs["fk_forearm.L"].lock_location = (True, True, True)
pbs["fk_forearm.L"].rotation_mode = 'XYZ'
# animation: action A (FK + the ik property + the extra bone) pushed to the NLA, action B active (IK hand location)
sc.frame_start, sc.frame_end = 1, 20
for f, r_, ik in ((1, 0.0, 1.0), (10, 0.9, 0.2), (20, 0.4, 0.0)):
    pbs["fk_forearm.L"].rotation_euler = (r_, 0, 0); pbs["fk_forearm.L"].keyframe_insert("rotation_euler", frame=f)
    pbs["ik_hand.L"]["ik"] = ik; pbs["ik_hand.L"].keyframe_insert('["ik"]', frame=f)
    pbs["user_extra"].rotation_quaternion = (1, r_, 0, 0); pbs["user_extra"].keyframe_insert("rotation_quaternion", frame=f)
actA = ob.animation_data.action
tr = ob.animation_data.nla_tracks.new(); tr.name = "UserTrack"
st = tr.strips.new("A", 1, actA)
ob.animation_data.action = None
for f, loc in ((1, (0, 0, 0)), (10, (0.03, 0.05, 0.1)), (20, (-0.02, 0.0, 0.15))):
    pbs["ik_hand.L"].location = loc; pbs["ik_hand.L"].keyframe_insert("location", frame=f)
actB = ob.animation_data.action
ctx.view_layer.update()


def survey():
    s = {}
    s["bones"] = sorted(b.name for b in A.bones)
    s["n_bones"] = len(A.bones)
    s["user_extra"] = "user_extra" in A.bones
    s["user_constraint_fk_forearm"] = [c.name for c in pbs["fk_forearm.L"].constraints] if "fk_forearm.L" in pbs else None
    s["user_extra_constraints"] = [c.type for c in pbs["user_extra"].constraints] if "user_extra" in pbs else None
    s["drivers"] = [(f.data_path, f.driver.expression) for f in ob.animation_data.drivers] if ob.animation_data else []
    s["bone_ids"] = {n: A.bones[n].get("bfa_rig_id") for n in ("fk_upper_arm.L", "fk_forearm.L", "DEF-forearm.L") if n in A.bones}
    s["arm_data_props"] = list(A.keys())
    s["object_props"] = [k for k in ob.keys()]
    s["pose_bone_props_fk_forearm"] = list(pbs["fk_forearm.L"].keys()) if "fk_forearm.L" in pbs else None
    s["ik_prop_value_frame1"] = pbs["ik_hand.L"].get("ik")
    s["collections"] = {c.name: (dict(c.items()) if c.keys() else {}, len(c.bones)) for c in A.collections_all}
    s["custom_shape"] = pbs["fk_forearm.L"].custom_shape.name if pbs["fk_forearm.L"].custom_shape else None
    s["custom_shape_scale"] = list(pbs["fk_forearm.L"].custom_shape_scale_xyz)
    s["bone_color"] = pbs["fk_forearm.L"].color.palette
    s["bbone_segments"] = A.bones["DEF-forearm.L"].bbone_segments
    s["envelope_distance"] = round(A.bones["DEF-forearm.L"].envelope_distance, 4)
    s["fk_hand_hidden"] = A.bones["fk_hand.L"].hide
    s["lock_location"] = list(pbs["fk_forearm.L"].lock_location)
    s["rotation_mode"] = pbs["fk_forearm.L"].rotation_mode
    ad = ob.animation_data
    s["active_action"] = ad.action.name if ad and ad.action else None
    s["nla"] = [(t.name, [(x.name, x.action.name if x.action else None) for x in t.strips]) for t in ad.nla_tracks] if ad else None
    s["fcurves_unresolved"] = []
    for act in (actA, actB):
        for fc in fcurves(act):
            try:
                ob.path_resolve(fc.data_path)
            except Exception:
                s["fcurves_unresolved"].append(fc.data_path)
    s["mesh_groups"] = sorted(g.name for g in mo.vertex_groups)
    s["mesh_modifier"] = [(m.type, m.object.name if m.object else None) for m in mo.modifiers]
    s["prop_parent"] = (prop.parent.name if prop.parent else None, prop.parent_type, prop.parent_bone)
    s["other_rig_bones"] = [b.name for b in oa.bones]
    s["selected"] = [o.name for o in ctx.selected_objects]
    s["active"] = ctx.view_layer.objects.active.name if ctx.view_layer.objects.active else None
    s["mode"] = ob.mode
    s["pose_position"] = A.pose_position
    s["matrix_world_is_identity"] = ob.matrix_world == Matrix.Identity(4)
    return s


before = survey()
pose_before = capture()
# select something else, then rebuild with the same inputs
for o in ctx.view_layer.objects:
    o.select_set(False)
oo.select_set(True); ctx.view_layer.objects.active = oo
t0 = time.perf_counter()
arm_graph.execute(tree)
R["rebuild_same_inputs_s"] = round(time.perf_counter() - t0, 4)
after = survey()
pose_after = capture()
R["survey_before"] = before
R["survey_after_same_inputs"] = after
R["changed_keys"] = sorted(k for k in before if before[k] != after[k])
R["pose_diff_same_inputs"] = diff(pose_before, pose_after)
# the prop in the hand after a rebuild with a MOVED elbow (no reseat code): how far does it jump at rest?
sc.frame_set(1)
ob.animation_data.action = None
for t in ob.animation_data.nla_tracks:
    t.mute = True
for pb in pbs:
    pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0)
ctx.view_layer.update()
hand_tail_before = ob.matrix_world @ A.bones["DEF-hand.L"].tail_local
prop_before = prop.matrix_world.translation.copy()
tree.nodes["In_Elbow"].outputs[0].default_value = (0.45, 0.03, 1.10)
tree.nodes["In_Wrist"].outputs[0].default_value = (0.72, 0.0, 0.93)
tree.nodes["In_Tip"].outputs[0].default_value = (0.83, 0.0, 0.86)
arm_graph.execute(tree)
ctx.view_layer.update()
R["moved_inputs"] = dict(hand_tip_moved_mm=round(1000 * ((ob.matrix_world @ A.bones["DEF-hand.L"].tail_local) - hand_tail_before).length, 2),
                         prop_moved_mm=round(1000 * (prop.matrix_world.translation - prop_before).length, 2),
                         prop_to_new_hand_tip_mm=round(1000 * (prop.matrix_world.translation - (ob.matrix_world @ A.bones["DEF-hand.L"].tail_local)).length, 2))

# ---- two graphs naming ONE armature: the right arm built by a second tree into "Arm"
bones_L = sorted(b.name for b in A.bones)
treeR, _gr, _br = arm_graph.build_arm_tree(name="Arm_IKFK_R", side=".R", armature_name="Arm",
                                            joints={"Shoulder": (-0.2, 0.0, 1.4), "Elbow": (-0.45, 0.03, 1.15), "Wrist": (-0.70, 0.0, 0.95), "Tip": (-0.80, 0.0, 0.88)})
try:
    arm_graph.execute(treeR)
    err = None
except Exception:
    err = traceback.format_exc()[-400:]
R["two_graphs_one_armature"] = dict(error=err, bones_before=bones_L, bones_after=sorted(b.name for b in bpy.data.objects["Arm"].data.bones),
                                    left_bones_left=sum(1 for b in bpy.data.objects["Arm"].data.bones if b.name.endswith(".L")),
                                    drivers_after=len(bpy.data.objects["Arm"].animation_data.drivers), mesh_groups=sorted(g.name for g in mo.vertex_groups))
# and back: running the left tree again removes the right arm
arm_graph.execute(tree)
R["two_graphs_back_to_left"] = dict(right_bones_left=sum(1 for b in bpy.data.objects["Arm"].data.bones if b.name.endswith(".R")),
                                    left_bones=sum(1 for b in bpy.data.objects["Arm"].data.bones if b.name.endswith(".L")))

# ---- a bone parented to a bone of an EXISTING armature (Get Bone node), without an Armature node
t3 = bpy.data.node_groups.new("Review_GetBone", "MantisTree")
gb = t3.nodes.new("xFormGetBone")
try:
    gb.inputs["Parent Armature"].default_value = "OtherRig"
except Exception as e:
    R["getbone_set_armature_error"] = str(e)[:200]
try:
    gb.inputs["Bone"].default_value = "root"
except Exception as e:
    R["getbone_set_bone_error"] = str(e)[:200]
inh = t3.nodes.new("linkInherit"); t3.links.new(gb.outputs["xForm Out"], inh.inputs["Parent"])
nb = t3.nodes.new("xFormBoneNode"); nb.inputs["Name"].default_value = "added_from_graph"
t3.links.new(inh.outputs["Inheritance"], nb.inputs["Relationship"])
vh = t3.nodes.new("InputVectorNode"); vh.outputs[0].default_value = (2.0, 0.0, 0.3)
vt = t3.nodes.new("InputVectorNode"); vt.outputs[0].default_value = (2.0, 0.0, 0.6)
m1 = t3.nodes.new("UtilityMatrixSetLocation"); t3.links.new(vh.outputs[0], m1.inputs["Location"])
m2 = t3.nodes.new("UtilitySetBoneMatrixTail"); t3.links.new(m1.outputs[0], m2.inputs["Matrix"]); t3.links.new(vt.outputs[0], m2.inputs["Tail Location"])
t3.links.new(m2.outputs[0], nb.inputs["Matrix"])
try:
    t3.do_live_update = False
    t3.update_tree(None, force=True)
    t3.execute_tree(ctx)
    err = None
except Exception:
    err = traceback.format_exc()[-500:]
R["bone_into_existing_armature_via_get_bone"] = dict(error=err, other_rig_bones=[b.name for b in oa.bones],
                                                       any_new_armature=[o.name for o in bpy.data.objects if o.type == 'ARMATURE'])

# ---- a run that fails half way: the arm made straight (elbow on the shoulder-wrist line)
n_before = len(bpy.data.objects["Arm"].data.bones)
tree.nodes["In_Elbow"].outputs[0].default_value = (0.45, 0.0, 1.175)
tree.nodes["In_Shoulder"].outputs[0].default_value = (0.2, 0.0, 1.4)
tree.nodes["In_Wrist"].outputs[0].default_value = (0.70, 0.0, 0.95)
try:
    arm_graph.execute(tree)
    err = None
except Exception:
    err = traceback.format_exc()[-500:]
arm_ob = bpy.data.objects["Arm"]
R["straight_arm_run"] = dict(error=err, bones_before=n_before, bones_after=len(arm_ob.data.bones), mode=arm_ob.mode,
                            nan_bones=[b.name for b in arm_ob.data.bones if any(x != x for x in b.head_local) or any(x != x for x in b.tail_local)],
                            pole_bone_length=(round(arm_ob.data.bones["ik_arm_pole.L"].length, 6) if "ik_arm_pole.L" in arm_ob.data.bones else None))
json.dump(R, open(OUT, "w"), indent=1, default=str)
print("REBUILD DONE", R["changed_keys"])
