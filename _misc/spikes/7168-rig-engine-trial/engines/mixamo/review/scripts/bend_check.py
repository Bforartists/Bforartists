"""Does a config bend elbows/knees the way the rig bends them at rest (the IK's bend side), or the other way?
usage: bend_check.py <config.json> <out.json> <armature> <variant> <upper> <lower> <end> [<upper> <lower> <end> ...]"""
import bpy, json, math, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv import *
from mathutils import Vector, Quaternion

A = args(); cfg = json.load(open(A[0])); out = A[1]; rig = bpy.data.objects[A[2]]; vname = A[3]; chains = [A[i:i + 3] for i in range(4, len(A), 3)]
pb = rig.pose.bones
v = [x for x in cfg["variants"] if x["name"] == vname][0]


def bend(c):
    upd(); h = pb[c[0]].head; k = pb[c[1]].head; a = pb[c[2]].head
    x = (a - h).normalized(); y = (k - h) - x * (k - h).dot(x)
    ang = math.degrees((k - h).angle(a - k))
    return y, ang


rest = {c[1]: bend(c) for c in chains}
for s in v.get("set", []):
    exec("rig." + s["path"] + " = " + repr(s["value"]), {"rig": rig})
for c in v["controls"]:
    p = pb[c["bone"]]; ax = "XYZ".index(c["axis"])
    if c["channel"] == "location":
        l = p.location.copy(); l[ax] += c["amount"]; p.location = l
    elif p.rotation_mode == "QUATERNION":
        vv = [0, 0, 0]; vv[ax] = 1; p.rotation_quaternion = p.rotation_quaternion @ Quaternion(vv, math.radians(c["amount"]))
    else:
        e = p.rotation_euler.copy(); e[ax] += math.radians(c["amount"]); p.rotation_euler = e
res = {}
for c in chains:
    y0, a0 = rest[c[1]]; y1, a1 = bend(c)
    same = y0.normalized().dot(y1.normalized()) if y0.length > 1e-6 and y1.length > 1e-6 else None
    res[c[1]] = {"rest_bend_deg": round(a0, 1), "posed_bend_deg": round(a1, 1), "posed_side_vs_rest_side_cos": round(same, 3) if same is not None else None,
                 "verdict": "same side as rest (natural)" if same and same > 0 else "opposite side (bends the other way)"}
dump(res, out); print("BEND", json.dumps(res))
