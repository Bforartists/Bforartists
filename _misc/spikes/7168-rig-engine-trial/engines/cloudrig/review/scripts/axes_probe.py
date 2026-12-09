"""World directions of the local axes the configs key, and what each config control moves (deform bones, mm)."""
import bpy, sys, os, json, math
from mathutils import Quaternion
sys.path.insert(0, os.path.dirname(__file__))
import rv_common as C
cfg = json.load(open(C.args()[0])); OUT = C.args()[1]
R = C.find_rig(); P = R.pose.bones
res = {"axes": {}, "effects": {}}
mw = R.matrix_world.to_3x3()
names = sorted({sp["bone"] for v in cfg["variants"] for sp in v["controls"]})
for n in names:
    m = (mw @ R.data.bones[n].matrix_local.to_3x3())
    res["axes"][n] = {"X": [round(x, 2) for x in m.col[0]], "Y": [round(x, 2) for x in m.col[1]], "Z": [round(x, 2) for x in m.col[2]],
                      "rotation_mode": P[n].rotation_mode, "locks": [list(P[n].lock_location), list(P[n].lock_rotation), P[n].lock_rotation_w]}


def reset():
    for pb in P:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)


for v in cfg["variants"]:
    reset()
    for s in v.get("set", []):
        i = s["path"].rfind("["); o = R.path_resolve(s["path"][:i]); o[s["path"][i + 2:-2]] = s["value"]
    R.update_tag(); bpy.context.view_layer.update()
    base = C.world_mats(R, C.deform_names(R))
    eff = []
    for sp in v["controls"]:
        pb = P[sp["bone"]]; ax = "XYZ".index(sp["axis"])
        if sp["channel"] == "rotation":
            a = math.radians(sp["amount"]); vv = [0, 0, 0]; vv[ax] = 1
            if pb.rotation_mode == 'QUATERNION':
                pb.rotation_quaternion = Quaternion(vv, a)
            else:
                e = [0, 0, 0]; e[ax] = a; pb.rotation_euler = e
        else:
            l = [0, 0, 0]; l[ax] = sp["amount"]; pb.location = l
        R.update_tag(); bpy.context.view_layer.update()
        m = C.world_mats(R, C.deform_names(R))
        t, r = C.cmp_mats(base, m)
        moved = sorted(n for n in m if (m[n].translation - base[n].translation).length > 1e-4 or
                       base[n].to_quaternion().rotation_difference(m[n].to_quaternion()).angle > 1e-3)
        eff.append({"control": "%s %s %s %s" % (sp["bone"], sp["channel"], sp["axis"], sp["amount"]), "mm": t, "deg": r, "deform_moved": len(moved)})
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0)
        R.update_tag(); bpy.context.view_layer.update()
    res["effects"][v["name"]] = eff
print(json.dumps(res, indent=0)[:3000])
C.dump(res, OUT)
