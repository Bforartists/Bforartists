"""Same file, same keyed pose: evaluated deform bones without the add-on, then with it registered (same process),
then after unregistering again. Scripts in the file are not run in any of the three states."""
import bpy, sys, os, math, json
from mathutils import Quaternion
sys.path.insert(0, os.path.dirname(__file__))
import rv_common as C
cfg = json.load(open(C.args()[0])); OUT = C.args()[1]
R = C.find_rig(); sc = bpy.context.scene
res = {"text_blocks": [t.name for t in bpy.data.texts], "addon_at_start": "bl_ext.user_default.cloudrig" in bpy.context.preferences.addons}


def setpose(var):
    for s in var.get("set", []):
        i = s["path"].rfind("["); o = R.path_resolve(s["path"][:i]); o[s["path"][i + 2:-2]] = s["value"]
    for sp in var["controls"]:
        pb = R.pose.bones[sp["bone"]]; ax = "XYZ".index(sp["axis"])
        if sp["channel"] == "rotation":
            a = math.radians(sp["amount"])
            if pb.rotation_mode == 'QUATERNION':
                v = [0, 0, 0]; v[ax] = 1; pb.rotation_quaternion = Quaternion(v, a)
            else:
                e = [0, 0, 0]; e[ax] = a; pb.rotation_euler = e
        else:
            l = [0, 0, 0]; l[ax] = sp["amount"]; pb.location = l
        prop = "location" if sp["channel"] == "location" else ("rotation_quaternion" if pb.rotation_mode == 'QUATERNION' else "rotation_euler")
        pb.keyframe_insert(prop, frame=1)
    for s in var.get("set", []):
        R.keyframe_insert(s["path"], frame=1)


def snap():
    sc.frame_set(2); sc.frame_set(1)
    R.update_tag(); bpy.context.view_layer.update()
    m = C.world_mats(R, C.deform_names(R))
    return m


out = {}
ORDER = cfg["variants"][::-1] if len(C.args()) > 2 else cfg["variants"]
for vi, var in enumerate(ORDER):
    if R.animation_data:
        R.animation_data.action = None  # keep the drivers (animation_data_clear would delete them)
    for pb in R.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
    setpose(var)
    a = snap()
    dbg = {"switch": [(s["path"], R.path_resolve(s["path"])) for s in var.get("set", [])],
           "ctrl": [(sp["bone"], R.pose.bones[sp["bone"]].rotation_mode, list(R.pose.bones[sp["bone"]].rotation_euler), list(R.pose.bones[sp["bone"]].location)) for sp in var["controls"]],
           "fcurves": len(R.animation_data.action.layers[0].strips[0].channelbags[0].fcurves) if R.animation_data and R.animation_data.action else None}
    import addon_utils
    addon_utils.enable("bl_ext.user_default.cloudrig", default_set=True, persistent=False)
    b = snap()
    addon_utils.disable("bl_ext.user_default.cloudrig", default_set=True)
    c = snap()
    rest = {n: m for n, m in a.items()}
    moved = max((m.translation - (R.matrix_world @ R.data.bones[n].matrix_local).translation).length for n, m in a.items()) * 1000
    out[var["name"]] = {"off_vs_on_mm_deg": C.cmp_mats(a, b), "off_vs_off_again": C.cmp_mats(a, c), "pose_moves_deform_mm": round(moved, 1), "dbg": dbg}
res["variants"] = out
print(res)
C.dump(res, OUT)
