"""Run on keyed_<S>.blend opened with --factory-startup and no tool code. Evaluates frames with plain Blender and compares with the numbers measured before saving."""
import bpy, sys, json, numpy as np
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/")
AA = sys.argv[sys.argv.index("--") + 1:]; subj = AA[0]; SUF = "_big" if len(AA) > 1 and AA[1] == "big" else ""
names = json.load(open(W + "results/keys_%s%s_names.json" % (subj, SUF)))["names"]; d = np.load(W + "results/keys_%s%s.npz" % (subj, SUF))
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; me = [o for o in bpy.data.objects if o.type == 'MESH']
sc = bpy.context.scene
def J():
    out = []
    for n in names:
        if n.endswith(".tip"): out.append(np.array(arm.pose.bones[n[:-4]].tail))
        else: out.append(np.array(arm.pose.bones[n].head))
    return np.array(out)
def mesh():
    dg = bpy.context.evaluated_depsgraph_get(); pts = []
    for ob in me:
        ev = ob.evaluated_get(dg); a = np.empty(len(ev.data.vertices) * 3, np.float32); ev.data.vertices.foreach_get("co", a); pts.append(a.reshape(-1, 3).astype(float))
    return np.concatenate(pts)
dj = []; dm = []
for f in range(1, 22):
    sc.frame_set(f); dj.append(float(np.linalg.norm(J() - d["Jf"][f - 1], axis=1).max() * 1e3)); dm.append(float(np.linalg.norm(mesh() - d["Mf"][f - 1], axis=1).max() * 1e3))
# jump away and back
sc.frame_set(21); sc.frame_set(1); back1 = float(np.linalg.norm(J() - d["Jf"][0], axis=1).max() * 1e3)
sc.frame_set(21); back21 = float(np.linalg.norm(J() - d["Jf"][20], axis=1).max() * 1e3)
res = dict(subject=subj, scripts_in_file=len(bpy.data.texts), joints_max_diff_mm=max(dj), mesh_max_diff_mm=max(dm), key_frames_joint_diff_mm=[dj[0], dj[20]], joints_diff_by_frame_mm=dj, back_to_1_mm=back1, back_to_21_mm=back21,
           drivers=len(arm.animation_data.drivers) if arm.animation_data else 0, constraints=sum(len(p.constraints) for p in arm.pose.bones))
json.dump(res, open(W + "results/t6_keys_reload_%s%s.json" % (subj, SUF), "w"), indent=1)
print("RELOAD", subj, "joints max diff %.6f mm mesh max diff %.6f mm  texts %d drivers %d constraints %d" % (max(dj), max(dm), res["scripts_in_file"], res["drivers"], res["constraints"]))
