"""Review test 3b: run on the saved keyed blend in a fresh process with --factory-startup. No kit code: joints are read from the bones listed in the
saved map, the mesh from the depsgraph. usage: <blend> -- <S> <variant>"""
import sys, json, math
import numpy as np, bpy
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/review/")
S_, V_ = sys.argv[sys.argv.index("--") + 1:][:2]
m = json.load(open(RV + "out/maps/%s_%s_keys_merged.json" % (S_, V_)))
# joint order: the kit's topological order is the order of the npz; rebuild it the same way (parents before children, map order)
J = m["joints"]; names = []; done = set()
def add(n):
    if n in done: return
    if J[n]["parent"]: add(J[n]["parent"])
    done.add(n); names.append(n)
for n in J: add(n)
arm = bpy.data.objects[m["armature"]]; meshes = [o for o in bpy.data.objects if o.type == 'MESH']
sc = bpy.context.scene; ref = np.load(RV + "out/s3_keys_%s_%s.npz" % (S_, V_))
info = dict(subject=S_, variant=V_, texts=len(bpy.data.texts), drivers=len(arm.animation_data.drivers) if arm.animation_data else 0,
            constraints=sum(len(p.constraints) for p in arm.pose.bones), autoexec=bool(bpy.app.autoexec_fail) if hasattr(bpy.app, "autoexec_fail") else None)
dj, dm = [], []
for k, fr in enumerate(range(1, 22)):
    sc.frame_set(fr); dg = bpy.context.evaluated_depsgraph_get()
    Mw = np.array(arm.matrix_world)
    P = np.array([Mw[:3, :3] @ np.array(arm.pose.bones[J[n]["bone"]].head if J[n]["end"] == "head" else arm.pose.bones[J[n]["bone"]].tail) + Mw[:3, 3] for n in names])
    out = []
    for ob in meshes:
        ev = ob.evaluated_get(dg); a = np.empty(len(ev.data.vertices) * 3, np.float32); ev.data.vertices.foreach_get("co", a)
        Mo = np.array(ob.matrix_world); out.append(a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3])
    M = np.concatenate(out)
    dj.append(float(np.linalg.norm(P - ref["Jf"][k], axis=1).max() * 1e3)); dm.append(float(np.linalg.norm(M - ref["Mf"][k], axis=1).max() * 1e3))
info["joint_max_diff_mm"] = max(dj); info["mesh_max_diff_mm"] = max(dm); info["by_frame_mesh_mm"] = dm
json.dump(info, open(RV + "out/s3_keys_reload_%s_%s.json" % (S_, V_), "w"), indent=1)
print("RELOAD", S_, V_, "joint max diff %.6f mm, mesh max diff %.6f mm, texts %d drivers %d constraints %d" % (max(dj), max(dm), info["texts"], info["drivers"], info["constraints"]))
