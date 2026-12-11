import sys, os, json
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/rv"))
import numpy as np, bpy
import r5
A = sys.argv[sys.argv.index("--") + 1:]
CODE, KIND, OUT = A[0], A[1], A[2]
G = r5.init(CODE, KIND, OUT, register=False); C, R, S = G["C"], G["R"], G["S"]
print("joints", S.N)
for i, n in enumerate(S.names): print(i, n, "parent", S.parent[i], S.names[S.parent[i]] if S.parent[i] >= 0 else None, "end" if S.is_end[i] else "", "dof" if i in list(S.dof_joints) else "")
print("mesh_follow", json.dumps(R.map["mesh_follow"]))
print("meshes", R.map["meshes"])
for n in R.map["meshes"]:
    ob = bpy.data.objects[n]; print(n, len(ob.data.vertices), len(ob.data.polygons), [(m.type, m.name) for m in ob.modifiers], [g.name for g in ob.vertex_groups][:80])
print("controls", [ (it[0], it[1], it[2]) for it in R.plan("keep")])
print("limbs", {k: (v["joints"], (v.get("ik") or {}).get("target"), v.get("switch")) for k, v in R.limbs.items()})
print("translate", R.map.get("translate"))
print("pins", R.map["pins"])
print("solver", R.map.get("solver"))
print("fps", bpy.context.scene.render.fps, bpy.context.scene.frame_start, bpy.context.scene.frame_end)
print("keytype GENERATED ok?")
ob = R.ob; pb = R.pb[R.plan("keep")[0][0]]
try:
    pb.keyframe_insert(data_path="location", frame=1, keytype='GENERATED'); print("GENERATED ok", [kp.type for fc in R._fcurves() for kp in fc.keyframe_points][:3])
except Exception as e: print("GENERATED fail", e)
print(bpy.app.version_string)
