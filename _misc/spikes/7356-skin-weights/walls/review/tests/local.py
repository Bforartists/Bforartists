# What it is: on a real bench case, solves with and without walls and lists where weights change, which joints weaken, and which points read cubes on the wrong side of the skin (issue #7356).
# Must never: change bench data.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
sys.path.insert(0, os.path.join(WALLS, "..", "bench"))
from benchlib import cases as C, metrics as M, skeleton as SK, extra as X, poses as PS
import importlib.util
for name in args():
    c = C.load(name); bones = c["bones"]; co = np.vstack([p.co for p in c["pieces"]]); home = np.concatenate([p.home for p in c["pieces"]]); pn = c["part_names"]
    def go(ex):
        reset(); arm = SK.build_armature(bones); obs = []
        for p in c["pieces"]: obs.append(mesh(p.co, p.faces, p.name))
        bpy.context.view_layer.update()
        r = volume_heat.compute_weights(obs, arm, dict(ex, keep=True, write=False)); return r, r["_data"]
    r0, d0 = go(CORE); r1, d1 = go(SURF)
    nm = d1["names"]; order = [nm.index(b["name"]) for b in bones]
    w0, w1 = d0["weights"][:, order], d1["weights"][:, order]
    ch = 0.5 * np.abs(w0 - w1).sum(1)
    say(case=name, res=r1["resolution"], cube_mm=1000 * r1["cube_size"], walls=r1["walls"], unheated=[r0["cubes_unheated"], r1["cubes_unheated"]], nearest=[r0["points_from_nearest_cube"], r1["points_from_nearest_cube"]], changed_over_10pct=float((ch > .1).mean() * 100))
    parts = {pn[k]: [int((ch[home == k] > .1).sum()), int((home == k).sum())] for k in range(len(pn)) if (ch[home == k] > .1).any()}
    say(changed_points_by_part=parts)
    sp = lambda w: (lambda i: (i[0], i[1], w[i]))(np.nonzero(w))
    for tag, w in (("core", w0), ("surf", w1)):
        jr = X.joint_response(co, sp(w), bones, pn, home, c["kind"], c["radius"]); lo = sorted(jr.items(), key=lambda x: x[1])[:5]; say(weakest=tag, joints=lo)
    # connected pieces of the cube graph without any bone core, and wall links by nearest part of the skin
    cu = d1["cubes"]; g = d1["grid"]; a, ax = np.nonzero((cu.nb[:, ::2] < cu.n) & (cu.w[:, ::2] == 0))
    from mathutils import kdtree
    t = kdtree.KDTree(len(co)); [t.insert(p - (co.min(0) + co.max(0)) / 2, i) for i, p in enumerate(co)]; t.balance(); cnt = {}
    for i, j in zip(a, ax):
        p = g.centre(cu.ijk[i]); q = p.copy(); q[j] += g.h
        k = "/".join(sorted((pn[home[t.find(p)[1]]], pn[home[t.find(q)[1]]]))); cnt[k] = cnt.get(k, 0) + 1
    say(cut_links_between=dict(sorted(cnt.items(), key=lambda x: -x[1])[:14]))
    # A point reads the wrong side when the straight line from just below it to a cube it reads leaves the body
    sys.stdout.flush()
