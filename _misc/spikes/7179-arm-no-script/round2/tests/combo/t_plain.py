# #7179, joined code: reopen a saved keyed switch (any program, scripts in files off) and compare every deform bone on
# every quarter frame with what the writing session showed. It must never save. Usage: <saved .blend> -- <out.json>
import bpy, sys, json, math
from mathutils import Vector, Quaternion

out = sys.argv[sys.argv.index("--") + 1]
ref = json.load(open(bpy.data.filepath + ".session.json"))
rig = bpy.data.objects[ref["rig"]]
for o in bpy.data.objects:
    if o.type == 'MESH':
        for m in o.modifiers:
            m.show_viewport = False
mm = deg = 0.0
for f, bones in ref["frames"].items():
    x = float(f)
    bpy.context.scene.frame_set(int(x), subframe=x - int(x))
    for n, (h, t, q) in bones.items():
        p = rig.pose.bones[n]
        mm = max(mm, (p.head - Vector(h)).length * 1000, (p.tail - Vector(t)).length * 1000)
        a = p.matrix.to_quaternion().rotation_difference(Quaternion(q)).angle
        deg = max(deg, math.degrees(min(a, 2 * math.pi - a)))
res = {"mm": round(mm, 4), "deg": round(deg, 3), "frames": len(ref["frames"]), "version": bpy.app.version_string,
       "autoexec_fail": bpy.app.autoexec_fail, "operators_present": hasattr(bpy.types, "BFA_RIG_OT_switch_ikfk")}
json.dump(res, open(out, "w"), indent=1)
print("PLAIN", res)
