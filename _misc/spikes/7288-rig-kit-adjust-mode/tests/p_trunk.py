# SPDX-License-Identifier: GPL-2.0-or-later
"""Probe: what a trunk growth (thickness window, jump up and down) gives on the four bodies: patch size, extent, ring components with their
position. Headless. -- <subject> [radius_min radius_max jump jump_down step]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import numpy as np
from bfa_rigging import limb, placement
subject = args()[0]
a = [float(x) for x in args()[1:]]
rmin, rmax, jump, jd, step = (a + [0.07, 0.30, 2.4, 1.7, 1.6][len(a):])[:5]
S = SUBJECTS[subject]
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", S["blend"]))
body = bpy.data.objects[S["obj"]]
dg = bpy.context.evaluated_depsgraph_get()
cache = limb.LimbCache(dg, body, proxy=os.environ.get("BFA_PROXY", "auto"))
R = refs(subject, body)
RF = {"light": "biped_light", "heavy": "biped_heavy", "female": "body_female_stylized", "male": "body_male_stylized"}[subject]
RR = json.load(open(os.path.join(W, "results", "ref_rigify_%s.json" % RF)))
OFF = Vector(RR["DEF-upper_arm.L"]["head"]) - R["L"]["shoulder"]
pel = Vector(RR["DEF-spine"]["head"]) - OFF; neck = Vector(RR["DEF-spine.004"]["head"]) - OFF
print("REF pelvis", [round(x, 3) for x in pel], "neck", [round(x, 3) for x in neck], "shoulderL", [round(x, 3) for x in R["L"]["shoulder"]], "hipL", [round(x, 3) for x in (Vector(RR["DEF-thigh.L"]["head"]) - OFF)])
seed_pts = [(pel + neck) / 2 + Vector((0, -0.1, 0)), (pel + neck) / 2 + Vector((0, 0.1, 0))]
for sp in seed_pts:
    # nearest face by proxy or by real ray: shoot a ray in +Y from the front
    o = Vector((sp.x, sp.y - 2.0, sp.z)) if sp.y < (pel.y) else Vector((sp.x, sp.y + 2.0, sp.z))
    d = Vector((0, 1, 0)) if o.y < sp.y else Vector((0, -1, 0))
    hits = [h for h in placement.all_hits(dg, o, d, 10.0) if h["obj"] == body]
    h = hits[0]
    cache.reset()
    sv = cache.face_verts(cache.nearest_face(h["location"]) if cache.is_proxy else h["face"])
    sc = cache.scale
    t0 = time.perf_counter()
    g = limb.grow(cache, sv, 2 * rmax / sc, jump=jump, step_limit=step, low=2 * rmin / sc, jump_down=jd)
    ms = (time.perf_counter() - t0) * 1000
    if g["acc"] is None:
        print("NOGROW", g["reason"], "seed", [round(x, 3) for x in h["location"]], "T of seed verts", [round(cache.Tl[int(v)], 3) for v in sv], "limit", round(2 * rmax / sc, 3), "ref pel", [round(x, 2) for x in pel]); continue
    acc = g["acc"]
    co = cache.co[acc] @ np.array(cache.M.to_3x3()).T + np.array(cache.M.translation)
    print("SEED", [round(x, 2) for x in h["location"]], "patch", int(acc.sum()), "of", cache.nv, "ms", round(ms, 1), "z", round(co[:, 2].min(), 2), round(co[:, 2].max(), 2), "x", round(co[:, 0].min(), 2), round(co[:, 0].max(), 2), "median T", round(g["median"] * sc, 3))
    ring = np.array(g["rej"], dtype=int)
    P = cache.co[ring] @ np.array(cache.M.to_3x3()).T + np.array(cache.M.translation)
    thr = 3.5 * float(np.median(cache.elen)) * sc
    n = len(ring)
    D = np.linalg.norm(P[:, None, :] - P[None, :, :], axis=2) < thr
    lab = np.arange(n)
    for _ in range(n):
        new = np.array([lab[D[i]].min() for i in range(n)])
        if (new == lab).all(): break
        lab = new
    print("  rings clustered thr", round(thr, 3), "ring verts", n)
    for k in sorted(set(lab.tolist()), key=lambda k: -(lab == k).sum()):
        w = P[lab == k]
        if len(w) < 3: continue
        m = w.mean(axis=0)
        print("  cluster", len(w), "centroid", [round(float(x), 3) for x in m], "z", round(float(w[:, 2].min()), 2), round(float(w[:, 2].max()), 2), "x", round(float(w[:, 0].min()), 2), round(float(w[:, 0].max()), 2))
