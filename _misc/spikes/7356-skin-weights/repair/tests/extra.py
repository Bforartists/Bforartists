# Issue #7356: two risks of solving every loose piece alone: a skin with unwelded seams, and a mesh
# of very many small pieces (time). Read-only.
import os, sys, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import bmesh
import shapes
import native_repaired as nr

out = {}
# Seams: cut the single-skin characters along a few planes, so coincident points are not joined.
for subj in ["biped_light", "quad_dog", "hand_realistic", "biped_heavy"]:
    objs, arm = load_subject(subj)
    obj = max(objs, key=lambda o: len(o.data.vertices))
    z = np.array([v.co.z for v in obj.data.vertices])
    cuts = np.quantile(z, [0.2, 0.4, 0.6, 0.8])
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    band = lambda f: int(np.searchsorted(cuts, f.calc_center_median().z))
    seam = [e for e in bm.edges if len({band(f) for f in e.link_faces}) > 1]
    bmesh.ops.split_edges(bm, edges=seam)
    bm.to_mesh(obj.data)
    bm.free()
    bpy.context.view_layer.update()
    names = deform_names(arm)
    Wn = native([obj], arm)[0][0]
    res = nr.compute_weights(obj, arm, {"pieces": "always"})
    Wr = read_weights(obj, names)
    co = {}
    for v in obj.data.vertices:
        co.setdefault(tuple(v.co), []).append(v.index)
    pairs = [(g[0], i) for g in co.values() for i in g[1:]]
    r = {"pieces": res["pieces"], "seam_pairs": len(pairs), "native_unweighted": unweighted(Wn),
         "repaired_unweighted": unweighted(Wr), "repaired_vs_native": diff(Wr, Wn)}
    for label, W in (("native", Wn), ("repaired", Wr)):
        d = np.array([np.abs(W[a] - W[b]).max() for a, b in pairs])
        r["seam_gap_" + label] = dict(max=round(float(d.max(initial=0)), 4), over01=int((d > 0.01).sum()))
    out["seams " + subj] = r
    print("@@E seams", subj, r, flush=True)

# Many pieces: small spheres along the two bones.
for count in (10, 100, 500):
    clear()
    rng = random.Random(count)
    parts = [shapes.sphere((rng.uniform(-.3, .3), rng.uniform(-.3, .3), rng.uniform(0, 1)), 0.02, 8, 5)
             for _ in range(count)]
    V, F = shapes.merge(*parts)
    obj = mesh_from("many", V, F)
    arm = armature_from(shapes.BONES)
    (Wn,), dt = native([obj], arm)
    res = nr.compute_weights(obj, arm, {"pieces": "always"})
    r = {"points": len(V), "native_seconds": round(dt, 3), "repaired_seconds": round(res["seconds"], 3),
         "native_unweighted": unweighted(Wn), "repaired_unweighted": unweighted(read_weights(obj, ["A", "B"]))}
    obj.vertex_groups.clear()
    obj.modifiers.clear()
    res = nr.compute_weights(obj, arm)
    r["on_failure_seconds"] = round(res["seconds"], 3)
    r["on_failure_unweighted"] = unweighted(read_weights(obj, ["A", "B"]))
    out["pieces %d" % count] = r
    print("@@E many", count, r, flush=True)
save_json("extra.json", out)
