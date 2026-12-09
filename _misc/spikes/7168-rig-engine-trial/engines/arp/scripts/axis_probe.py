"""Empirical world direction of each local channel/axis of the listed bones.
args: out.json  bone1,bone2,...  [prop=value ...]"""
import bpy, sys, json, math
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
out, names = a[0], a[1].split(",")
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
for kv in a[2:]:
    b, p, v = kv.split("|")
    rig.pose.bones[b][p] = float(v)
vl = bpy.context.view_layer
vl.update()
res = {}
M = rig.matrix_world
def tip(pb):
    m = M @ pb.matrix
    return m.translation.copy(), m.to_3x3().col[1].copy(), (m.translation + m.to_3x3().col[1] * pb.length)
for n in names:
    pb = rig.pose.bones[n]
    pb.rotation_mode = 'XYZ' if pb.rotation_mode in ('QUATERNION', 'AXIS_ANGLE') else pb.rotation_mode
    r = {}
    base = tip(pb)
    for ax in range(3):
        l0 = list(pb.location); l = list(l0); l[ax] += 0.1; pb.location = l; vl.update()
        t = tip(pb); d = (t[0] - base[0]); r["loc%s" % "XYZ"[ax]] = [round(x, 3) for x in d]
        pb.location = l0; vl.update()
        e0 = list(pb.rotation_euler); e = list(e0); e[ax] += math.radians(30); pb.rotation_euler = e; vl.update()
        t = tip(pb); d = t[2] - base[2]; r["rot%s_tip" % "XYZ"[ax]] = [round(x, 3) for x in d]
        # swing of bone axis
        r["rot%s_yaxis" % "XYZ"[ax]] = [round(x, 3) for x in (t[1] - base[1])]
        pb.rotation_euler = e0; vl.update()
    r["locks"] = {"loc": list(pb.lock_location), "rot": list(pb.lock_rotation), "scale": list(pb.lock_scale)}
    r["rotmode"] = pb.rotation_mode
    res[n] = r
json.dump(res, open(out, "w"), indent=1)
