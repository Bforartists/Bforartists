"""Reviewer's genericity probe: facts about a rig file that the frozen harness assumes away.

  bforartists -b --factory-startup <file> --python generic_probe.py -- <armature> <out.json>
"""
import bpy, sys, json, math
from collections import Counter

argv = sys.argv[sys.argv.index("--") + 1:]
rig = bpy.data.objects[argv[0]]
OUT = argv[1]
vl = bpy.context.view_layer
res = {"armature": rig.name}
pbs = rig.pose.bones


def is_identity(pb):
    q = pb.rotation_quaternion
    return (pb.location.length < 1e-6 and abs(q.w - 1) < 1e-6 and abs(q.x) + abs(q.y) + abs(q.z) < 1e-6
            and pb.rotation_euler.to_quaternion().angle < 1e-6 and abs(pb.rotation_axis_angle[0]) < 1e-6
            and (pb.scale - pb.scale.__class__((1, 1, 1))).length < 1e-6)


nonid = [pb.name for pb in pbs if not is_identity(pb)]
res["bones_with_non_rest_pose_as_saved"] = {"count": len(nonid), "sample": nonid[:15]}
# effect of the harness's reset_pose on deform bones
dn = [b.name for b in rig.data.bones if b.use_deform]


def dmat():
    vl.update()
    ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return {n: (ev.matrix_world @ ev.pose.bones[n].matrix).copy() for n in dn}


a = dmat()
# also: rest-pose (pose_position REST) vs saved pose
saved = {pb.name: (pb.location.copy(), pb.rotation_quaternion.copy(), pb.rotation_euler.copy(),
                   tuple(pb.rotation_axis_angle), pb.scale.copy()) for pb in pbs}
for pb in pbs:
    pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0)
    pb.rotation_axis_angle = (0, 0, 1, 0); pb.scale = (1, 1, 1)
b = dmat()
mm = max((a[n].translation - b[n].translation).length for n in dn) * 1000 if dn else 0
dg = max(math.degrees(a[n].to_quaternion().rotation_difference(b[n].to_quaternion()).angle) for n in dn) if dn else 0
res["harness_reset_pose_moves_deform_bones_mm_deg"] = [round(mm, 3), round(min(dg, 360 - dg), 3)]
for pb in pbs:
    l, q, e, aa, s = saved[pb.name]
    pb.location, pb.rotation_quaternion, pb.rotation_euler, pb.rotation_axis_angle, pb.scale = l, q, e, aa, s
vl.update()
# rest pose vs pose as saved (deform bones)
rest = {n: rig.matrix_world @ rig.data.bones[n].matrix_local for n in dn}
mm2 = max((a[n].translation - rest[n].translation).length for n in dn) * 1000 if dn else 0
res["saved_pose_vs_rest_deform_mm"] = round(mm2, 3)
res["rotation_modes"] = dict(Counter(pb.rotation_mode for pb in pbs))
res["bones_with_locked_channels"] = sum(1 for pb in pbs if any(pb.lock_location) or any(pb.lock_rotation) or any(pb.lock_scale))
res["custom_shapes"] = sum(1 for pb in pbs if pb.custom_shape)
res["constraint_types"] = dict(Counter(c.type for pb in pbs for c in pb.constraints))
res["object_level"] = {"rig_parent": rig.parent.name if rig.parent else None,
                       "rig_constraints": [c.type for c in rig.constraints],
                       "rig_object_drivers": sum(1 for fc in (rig.animation_data.drivers if rig.animation_data else [])
                                                 if not fc.data_path.startswith("pose.bones"))}
# drivers whose owner is not a bone
own = Counter()
for idb in (rig, rig.data):
    if idb.animation_data:
        for fc in idb.animation_data.drivers:
            p = fc.data_path
            own["bone" if ('bones["' in p) else p.split("[")[0].split(".")[0]] += 1
res["driver_owner_kinds"] = dict(own)
var_types = Counter()
ext_targets = Counter()
for idb in (rig, rig.data):
    if idb.animation_data:
        for fc in idb.animation_data.drivers:
            for v in fc.driver.variables:
                var_types[v.type] += 1
                for t in v.targets:
                    if t.id is not None and t.id not in (rig, rig.data):
                        ext_targets[type(t.id).__name__ + ":" + t.id.name] += 1
res["driver_variable_types"] = dict(var_types)
res["driver_targets_outside_rig"] = dict(ext_targets)
# objects depending on the rig (hidden by the harness's armature-only isolation)
dep = []
for o in bpy.data.objects:
    if o is rig:
        continue
    why = []
    if o.parent is rig:
        why.append("parent_" + o.parent_type)
    for m in getattr(o, "modifiers", []):
        if m.type == 'ARMATURE' and m.object is rig:
            why.append("armature_mod")
    for c in o.constraints:
        if getattr(c, "target", None) is rig:
            why.append("obj_constraint_" + c.type)
    if why:
        dep.append({"name": o.name, "type": o.type, "why": why, "in_view_layer": o.name in vl.objects})
res["objects_depending_on_rig"] = dep
meshes = []
for o in bpy.data.objects:
    if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object is rig for m in o.modifiers):
        ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
        meshes.append({"name": o.name, "verts": len(o.data.vertices), "evaluated_verts": len(ev.data.vertices),
                       "shape_keys": len(o.data.shape_keys.key_blocks) if o.data.shape_keys else 0,
                       "modifiers": [(m.type, m.show_viewport, getattr(m, "levels", None),
                                      getattr(m, "use_deform_preserve_volume", None)) for m in o.modifiers]})
res["bound_meshes"] = meshes
res["view_layer_objects"] = len(vl.objects)
ad = rig.animation_data
res["rig_action_as_saved"] = ad.action.name if ad and ad.action else None
res["rig_nla_tracks"] = len(ad.nla_tracks) if ad else 0
res["actions_in_file"] = len(bpy.data.actions)
res["texts"] = [t.name for t in bpy.data.texts]
json.dump(res, open(OUT, "w"), indent=1, default=str)
print("GENERIC", json.dumps(res)[:1500])
