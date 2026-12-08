# dump evaluated deform bone matrices for named poses, plus driver / switch state. args: <config.json> <out.json>
import bpy, sys, json, math, ast
from mathutils import Quaternion
args = sys.argv[sys.argv.index("--") + 1:]
cfg = json.load(open(args[0])); out = {}
rig = bpy.data.objects[cfg["armature"]]
ai = {"X": 0, "Y": 1, "Z": 2}
has_group = hasattr(bpy.types.Object, "RGC_Armature_GrupsProps")
out["group_registered"] = has_group
def reset():
    for pb in rig.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
def apply(spec, f=1.0):
    pb = rig.pose.bones[spec["bone"]]; ax = ai[spec["axis"]]
    if spec["channel"] == "location":
        l = list(pb.location); l[ax] += spec["amount"] * f; pb.location = l
    else:
        v = [0, 0, 0]; v[ax] = 1; ang = math.radians(spec["amount"]) * f
        if pb.rotation_mode == 'QUATERNION': pb.rotation_quaternion = pb.rotation_quaternion @ Quaternion(v, ang)
        else:
            e = list(pb.rotation_euler); e[ax] += ang; pb.rotation_euler = e
def setp(path, val):
    if has_group and "RGC_Armature_GrupsProps" in path:
        rig.RGC_Armature_GrupsProps[0][ast.literal_eval(path[path.rfind("[") + 1:-1])] = val; rig.update_tag(); bpy.context.view_layer.update(); return
    i = path.rfind("["); parent = rig.path_resolve(path[:i]); parent[ast.literal_eval(path[i + 1:-1])] = val; rig.update_tag(); bpy.context.view_layer.update()
def dmat():
    bpy.context.view_layer.update(); ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return {b.name: [x for r in (ev.matrix_world @ ev.pose.bones[b.name].matrix) for x in r] for b in rig.data.bones if b.use_deform}
def drivers():
    res = {"total": 0, "target_resolves": 0, "target_missing": 0, "driver_is_valid": 0, "vars_unresolved": 0}
    ad = rig.animation_data
    if not ad: return res
    for fc in ad.drivers:
        res["total"] += 1
        try: rig.path_resolve(fc.data_path); res["target_resolves"] += 1
        except Exception: res["target_missing"] += 1
        res["driver_is_valid"] += 1 if fc.is_valid else 0
        for v in fc.driver.variables:
            for t in v.targets:
                if t.id is not None:
                    try: t.id.path_resolve(t.data_path)
                    except Exception: res["vars_unresolved"] += 1; break
    return res
out["rest_pose_state"] = {"drivers": drivers()}
infl = {}
for n in ("rot_leg_L.001", "rot_leg_L.002", "rot_arm_L.001", "ik_leg_L.002", "ik_arm_L.002"):
    if n in rig.pose.bones: infl[n] = [(c.name, round(c.influence, 3)) for c in rig.pose.bones[n].constraints]
out["constraint_influences_at_load"] = infl
poses = {}
reset(); bpy.context.view_layer.update()
poses["rest_as_loaded"] = dmat()
for var in cfg["variants"]:
    reset()
    olds = []
    for s in var.get("set", []):
        try: setp(s["path"], s["value"])
        except Exception as e: out.setdefault("set_errors", []).append(str(e)[:100])
    for c in var["controls"]: apply(c)
    poses["pose_" + var["name"]] = dmat()
    out["after_pose_" + var["name"] + "_influences"] = {n: [(c.name, round(c.influence, 3)) for c in rig.pose.bones[n].constraints] for n in infl}
    reset()
out["poses"] = poses
out["drivers_after"] = drivers()
json.dump(out, open(args[1], "w"))
print("DUMPED", args[1])
