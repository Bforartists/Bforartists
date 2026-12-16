# SPDX-License-Identifier: GPL-2.0-or-later
"""Review, headless (no GPU): the two sculpted arms, 12 seeds each (6 along the arm's principal axis x 2 views: front -Y and side +X, parallel rays),
limb radius 0.3 as the launcher sets it. Per seed: found, the reason when not, the search time on a COLD patch (the patch cache emptied before each seed,
the proxy kept), the joints; the proxy build time once. The 3k arm is the booleaned one (7 shells). Also: does the found limb run the whole arm (length)?"""
import bpy, sys, os, json, time
import numpy as np
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.join(os.path.dirname(HERE), "work")
sys.path.insert(0, W)
sys.dont_write_bytecode = True
OUT = sys.argv[sys.argv.index("--") + 1]
from bfa_rigging import drop, limb
defn = drop.read_definition_from_file(os.path.join(W, "bfa_rigging", "parts.blend"), "Part Arm")
res = {}
for name, tag in (("Mirrored skin modifier mesh.001__0.001", "198k"), ("Mirrored skin modifier mesh__0.001", "3k_booleaned")):
    obj = bpy.data.objects[name]
    n = len(obj.data.vertices)
    c = np.empty(n * 3, np.float32); obj.data.vertices.foreach_get("co", c)
    M = np.array(obj.matrix_world)
    w = c.reshape(n, 3).astype(np.float64) @ M[:3, :3].T + M[:3, 3]
    ctr = w.mean(axis=0)
    _u, _s, vt = np.linalg.svd(w[::max(1, n // 4000)] - ctr, full_matrices=False)
    ax = vt[0]
    pr = (w - ctr) @ ax
    dg = bpy.context.evaluated_depsgraph_get()
    t0 = time.perf_counter()
    cache = drop.get_cache(dg, obj)
    first_ms = (time.perf_counter() - t0) * 1000
    rows = []
    for f in (0.08, 0.25, 0.42, 0.58, 0.75, 0.92):
        tt = pr.min() + f * (pr.max() - pr.min())
        slab = np.nonzero(np.abs(pr - tt) < 0.02 * (pr.max() - pr.min()))[0]
        # two surface vertices of the slab: the most frontal (-Y) and the most lateral (+X); the ray comes straight at each along its normal, from 0.4 m out
        nr = np.empty(n * 3, np.float32); obj.data.vertex_normals.foreach_get("vector", nr); nr = nr.reshape(n, 3) @ np.linalg.inv(M[:3, :3])
        for vn, vi in (("front", slab[np.argmin(w[slab, 1])]), ("side", slab[np.argmax(w[slab, 0])])):
            nn_ = Vector(nr[vi]).normalized()
            d = -nn_
            aim = Vector(w[vi])
            cache.patch_cache = {}
            t1 = time.perf_counter()
            st = drop.make_state(dg, bpy.context.scene, defn, "arm", aim - d * 0.4, d, max_radius=0.3)
            ms = (time.perf_counter() - t1) * 1000
            t = st.get("tube") or {}
            rows.append(dict(frac=f, view=vn, kind=st.get("kind"), target=st.get("target"), reason=(st.get("reason") or "")[:80], ms=round(ms, 1),
                             length=round(t.get("length", 0.0), 3), joints={nm: [round(x, 3) for x in p] for nm, p, _s in t.get("joints", [])}))
    ok = [r for r in rows if r["kind"] == "ok" and r["target"] == name]
    res[tag] = dict(vertices=n, cache_first_ms=round(first_ms, 1), proxy=cache.proxy_info and {k: (round(v, 1) if isinstance(v, float) else v) for k, v in cache.proxy_info.items() if k in ("verts", "ms", "ms_remesh", "ms_snap")},
                    found=len(ok), n=len(rows), search_ms_median=sorted(r["ms"] for r in rows)[len(rows) // 2], search_ms_max=max(r["ms"] for r in rows),
                    lengths=sorted(set(r["length"] for r in ok)), rows=rows)
    print("SCULPT", tag, json.dumps({k: v for k, v in res[tag].items() if k != "rows"}))
    for r in rows:
        if r["kind"] != "ok":
            print("   miss", r["frac"], r["view"], r["reason"])
json.dump(res, open(OUT, "w"), indent=1, default=str)
