"""For each control of each variant alone (at full amount): world rotation vector (deg) and displacement (mm) of the
named deform bones. args: config.json out.json bone1,bone2"""
import bpy, sys, json, math, importlib.util
a = sys.argv[sys.argv.index("--") + 1:]
cfg = json.load(open(a[0])); names = a[2].split(",")
rig = bpy.data.objects[cfg["armature"]]
M = rig.matrix_world
vl = bpy.context.view_layer
def snap():
    vl.update(); return {n: (M @ rig.pose.bones[n].matrix) for n in names}
def setp(path, v):
    rig.path_resolve(path.rsplit(".", 0)[0]) if False else None
    import re
    m = re.match(r'pose\.bones\["(.+?)"\]\["(.+?)"\]', path); rig.pose.bones[m.group(1)][m.group(2)] = v
def apply(sp, f):
    pb = rig.pose.bones[sp["bone"]]; ax = "XYZ".index(sp["axis"])
    if pb.rotation_mode in ('QUATERNION', 'AXIS_ANGLE'): pb.rotation_mode = 'XYZ'
    if sp["channel"] == "rotation":
        e = list(pb.rotation_euler); e[ax] = math.radians(sp["amount"]) * f; pb.rotation_euler = e
    else:
        l = list(pb.location); l[ax] = sp["amount"] * f; pb.location = l
res = {}
for v in cfg["variants"]:
    for s in v["set"]: setp(s["path"], s["value"])
    base = snap(); out = []
    for sp in v["controls"]:
        apply(sp, 1.0); now = snap(); r = {}
        for n in names:
            q = (now[n].to_3x3() @ base[n].to_3x3().inverted()).to_quaternion()
            ax, ang = q.to_axis_angle()
            rv = [round(math.degrees(ang) * x, 1) for x in ax]
            d = [round((now[n].translation[i] - base[n].translation[i]) * 1000) for i in range(3)]
            if max(map(abs, rv)) > 0.3 or max(map(abs, d)) > 1: r[n] = {"rot_deg_world": rv, "move_mm": d}
        out.append({"ctl": "%s %s%s %g" % (sp["bone"], sp["channel"][:3], sp["axis"], sp["amount"]), "moved": r})
        apply(sp, 0.0); snap()
    res[v["name"]] = out
json.dump(res, open(a[1], "w"), indent=1)
