# What it is: an experiment (#7356 review), not part of the method: stored weights of a bench run, averaged a few times
#   along the edges of the mesh, then measured by the bench. Answers: are the long edges and hard borders of the volume
#   weights a thin line that a small skin smoothing removes? Must never: be taken for a method; it solves nothing.
import os, sys, time
import numpy as np
REV = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); RES = os.path.join(os.path.dirname(REV), "bench_results")

def run(source, passes, mesh_obj, arm):
    t = time.perf_counter(); case = sys.argv[sys.argv.index("--case") + 1]
    meshes = list(mesh_obj) if isinstance(mesh_obj, (list, tuple)) else [mesh_obj]
    z = np.load(os.path.join(RES, source, case + ".npz")); names = [str(x) for x in np.load(os.path.join(RES, "geo", case + ".npz"))["bones"]]
    n = sum(len(m.data.vertices) for m in meshes); w = np.zeros((n, len(names)), np.float32); w[z["vi"], z["bi"]] = z["w"]
    has = w.sum(1) > 1e-4; w /= np.maximum(w.sum(1, keepdims=True), 1e-20)
    e, base = [], 0
    for m in meshes:
        a = np.empty(2 * len(m.data.edges), np.int64); m.data.edges.foreach_get("vertices", a); e.append(a.reshape(-1, 2) + base); base += len(m.data.vertices)
    e = np.concatenate(e); deg = np.maximum(np.bincount(e.ravel(), minlength=n), 1)[:, None]
    for _ in range(passes):                                   # half of itself, half of the neighbours' average
        s = np.stack([np.bincount(e[:, 0], w[e[:, 1], b], n) + np.bincount(e[:, 1], w[e[:, 0], b], n) for b in range(len(names))], 1)
        w = 0.5 * w + 0.5 * s / deg
    if passes:                                                # as the method: 4 bones, nothing under 0.005
        cut = np.sort(w, 1)[:, -4][:, None]; w = np.where((w < cut) | (w < 0.005), 0, w); w /= np.maximum(w.sum(1, keepdims=True), 1e-20)
    w[~has] = 0; base = 0
    for m in meshes:
        k = len(m.data.vertices)
        for i, name in enumerate(names):
            g = m.vertex_groups.get(name)
            if g: g.remove(range(k))
            else: g = m.vertex_groups.new(name=name)
            for v in np.flatnonzero(w[base:base + k, i] > 0): g.add((int(v),), float(w[base + v, i]), "REPLACE")
        mod = m.modifiers.new("Armature", "ARMATURE"); mod.object = arm; mod.use_vertex_groups, mod.use_bone_envelopes = True, False
        base += k
    return {"ok": True, "seconds": time.perf_counter() - t, "message": "replay of %s, %d passes" % (source, passes)}
