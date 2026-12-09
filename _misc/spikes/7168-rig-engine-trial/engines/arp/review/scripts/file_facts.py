"""Facts stored in the file the trial relies on, plus Match to Rig without the two stand-ins. -- <armature> <out> [try_bare]"""
import bpy, os, importlib.util
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("rv", os.path.join(here, "rv_common.py"))
rv = importlib.util.module_from_spec(spec); spec.loader.exec_module(rv)
A = rv.argv(); rig = bpy.data.objects[A[0]]
res = {}
posed = []
for pb in rig.pose.bones:
    q = pb.rotation_quaternion; e = pb.rotation_euler
    if pb.location.length > 1e-6 or (pb.rotation_mode == 'QUATERNION' and abs(q.w - 1) > 1e-6) or \
       (pb.rotation_mode not in ('QUATERNION', 'AXIS_ANGLE') and max(abs(x) for x in e) > 1e-6) or (pb.scale - pb.scale.__class__((1, 1, 1))).length > 1e-6:
        posed.append((pb.name, [round(x, 4) for x in pb.location], [round(x, 4) for x in e], pb.rotation_mode))
res["pose_values_in_file"] = posed
meshes = rv.bound_meshes(rig)
res["armature_modifiers"] = [(m.name, [(md.type, getattr(md, "use_deform_preserve_volume", None), md.show_viewport) for md in m.modifiers]) for m in meshes]
w = rv.weights(rig)
weighted = {g for d in w.values() for (_, g) in d}
res["deform_without_weights"] = sorted(b.name for b in rig.data.bones if b.use_deform and b.name not in weighted)
res["weighted_not_deform"] = sorted(g for g in weighted if g in rig.data.bones and not rig.data.bones[g].use_deform)
res["weighted_groups_not_bones"] = sorted(g for g in weighted if g not in rig.data.bones)
res["control_deform_with_weights"] = sorted(b.name for b in rig.data.bones if b.use_deform and b.name.startswith("c_") and b.name in weighted)
if len(A) > 2:
    ok, ms = rv.enable_arp()
    rv.select_only(rig)
    tries = {}
    try:   # no stand-in, no viewport override
        r = bpy.ops.arp.match_to_rig(); tries["bare"] = str(r)
    except Exception as e:
        tries["bare"] = repr(e)[-200:]
    bpy.context.preferences.edit.use_global_undo = True
    if bpy.context.mode != 'OBJECT':
        try: bpy.ops.object.mode_set(mode='OBJECT')
        except Exception: pass
    try:   # viewport override, no Bone.select stand-in
        with bpy.context.temp_override(**rv.v3d()):
            r = bpy.ops.arp.match_to_rig(); tries["viewport_only"] = str(r)
    except Exception as e:
        tries["viewport_only"] = repr(e)[-200:]
    bpy.context.preferences.edit.use_global_undo = True
    res["match_without_stand_ins"] = tries
rv.dump(res, A[1])
print("FACTS", len(posed), res["armature_modifiers"], len(res["deform_without_weights"]), res["weighted_not_deform"][:5], res.get("match_without_stand_ins"))
