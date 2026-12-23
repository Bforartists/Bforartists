# Test (#7179): world matrices of the deform bones on every quarter frame of a saved file. Run in both programs.
import bpy, sys, json
out = sys.argv[sys.argv.index("--") + 1]
sc = bpy.context.scene
r = bpy.data.objects["Arm"]
data = {"autoexec_fail": bpy.app.autoexec_fail, "version": bpy.app.version_string, "operators_present": hasattr(bpy.types, "BFA_RIG_OT_switch_ikfk"),
        "texts": len(bpy.data.texts), "keys": sum(len(f.keyframe_points) for l in r.animation_data.action.layers for s in l.strips for c in s.channelbags for f in c.fcurves),
        "frames": {}}
for i in range(4, 45 * 4 + 1):
    x = i / 4
    sc.frame_set(int(x), subframe=x - int(x))
    data["frames"][str(x)] = {p.name: [list(row) for row in (r.matrix_world @ p.matrix)] + [list(r.matrix_world @ p.tail)] for p in r.pose.bones if p.bone.use_deform}
json.dump(data, open(out, "w"))
print("DUMPED", data["version"], data["autoexec_fail"], data["operators_present"], data["keys"])
