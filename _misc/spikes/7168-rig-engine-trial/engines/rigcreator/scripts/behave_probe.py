# limb behaviour on the generated rig: knee vs pole plane, ankle reaches target, bone scale (stretch), toe height. args: json spec, out
import bpy, sys, json, math
from mathutils import Matrix, Vector
args = sys.argv[sys.argv.index("--") + 1:]; S = json.loads(args[0]); out = args[1]
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith("RC RIG")][0]
W = rig.matrix_world
def ev():
    bpy.context.view_layer.update(); return rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
def head(e, n): return W @ e.pose.bones[n].head
def tail(e, n): return W @ e.pose.bones[n].tail
ctl = rig.pose.bones[S["target"]]
def reset():
    for pb in rig.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
def measure(tag, R0):
    e = ev(); hip = head(e, S["hip"]); knee = head(e, S["knee"]); ank = head(e, S["ankle"]); pole = head(e, S["pole"])
    n = (ank - hip).cross(pole - hip); d = abs((knee - hip).dot(n.normalized())) * 1000 if n.length > 1e-9 else 0
    tgt = head(e, S["target"]); err = (ank - tgt).length * 1000
    L0 = R0["len_thigh"] ; Lt = (knee - hip).length; Ls = (ank - knee).length
    res = {"knee_off_pole_plane_mm": round(d, 1), "ankle_to_target_head_mm": round(err, 1), "thigh_len_ratio": round(Lt / R0["len_thigh"], 3), "shin_len_ratio": round(Ls / R0["len_shin"], 3)}
    if S.get("toe"):
        res["toe_tip_height_mm"] = round(tail(e, S["toe"]).z * 1000, 1)
    return res
reset(); e = ev(); R0 = {"len_thigh": (head(e, S["knee"]) - head(e, S["hip"])).length, "len_shin": (head(e, S["ankle"]) - head(e, S["knee"])).length}
if S.get("toe"): R0["toe0"] = round(tail(e, S["toe"]).z * 1000, 1)
res = {"rest": measure("rest", R0), "toe_tip_rest_height_mm": R0.get("toe0")}
base = ctl.matrix.copy(); h = base.translation.copy()
def mv(tag, M):
    reset(); ctl.matrix = M @ base if False else M; res[tag] = measure(tag, R0)
def T(v): return Matrix.Translation(Vector(v))
def Rw(axis, deg):
    hw = W @ h
    return Matrix.Translation(hw) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-hw)
Wi = W.inverted()  # armature space = world here (rig is only translated)
def world_to_arm(M): return Wi @ M @ W
cases = {"foot_up_0.15": T((0, 0, 0.15)), "foot_sideways_0.10": T((0.10, 0, 0.0)),
         "foot_yaw_30deg_about_vertical": Rw('Z', 30), "foot_side_roll_20deg_about_forward": Rw('Y', 20), "foot_pitch_25deg": Rw('X', 25), "foot_beyond_reach_0.5_forward": T((0, S.get("fwd", -1) * 0.5, 0.0))}
for k, M in cases.items():
    reset(); ctl.matrix = world_to_arm(M) @ base; res[k] = measure(k, R0)
# pole move with the foot at rest
reset(); pc = rig.pose.bones[S["pole_ctl"]]; pb0 = pc.matrix.copy(); pc.matrix = world_to_arm(T((0.1, 0, 0))) @ pb0; res["pole_0.1_sideways"] = measure("pole", R0)
json.dump(res, open(out, "w"), indent=1)
for k, v in res.items(): print(k, v)
