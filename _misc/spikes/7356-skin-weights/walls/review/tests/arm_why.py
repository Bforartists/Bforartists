# What it is: why torso points still follow the pressed arm although walls are on (issue #7356).
# Must never: change bench data.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
sys.path.insert(0, os.path.join(WALLS, "..", "bench"))
from benchlib import cases as C, metrics as M
from mathutils.bvhtree import BVHTree
from mathutils import Vector
import vh_core
c = C.load("heavy_arm_touch"); p = c["pieces"][0]; co, home, pn, bones = p.co, p.home, c["part_names"], c["bones"]; nm = [b["name"] for b in bones]
arm = [f for f in p.faces if all(home[i] == pn.index("arm.L") for i in f)]; tor = [f for f in p.faces if all(pn[home[i]] in ("torso", "leg.L") for i in f)]; all_t = BVHTree.FromPolygons(co.tolist(), p.faces)
ta, tt = BVHTree.FromPolygons(co.tolist(), arm), BVHTree.FromPolygons(co.tolist(), tor)
def signed(t, q):
    a, n, i, d = t.find_nearest(Vector(q)); return (1 if (Vector(q) - a).dot(n) > 0 else -1) * d * 1000
for b in bones:
    if b["name"].startswith(("DEF-upper_arm.L", "DEF-forearm.L")):
        H, T = np.array(b["head"]), np.array(b["tail"]); q = [H + (T - H) * t for t in np.linspace(.05, .95, 7)]
        seg = [(H, T)]; r = vh_core.local_radius(all_t, seg)[1][0]
        say(bone=b["name"], mm_to_arm_skin=[round(signed(ta, x), 1) for x in q], mm_to_torso_skin=[round(signed(tt, x), 1) for x in q], core_radius_mm=(500 * r).round(1).tolist())
for m, root in (("v_core", "../bench/results"), ("v_surf", "../bench/results"), ("r_full", "bench/results")):
    z = np.load(os.path.join(REV, root, m, "heavy_arm_touch.npz")); w = M.dense((z["vi"].astype(int), z["bi"].astype(int), z["w"].astype(float)), len(co), len(nm))
    a = w[:, [i for i, n in enumerate(nm) if n.startswith(("DEF-upper_arm.L", "DEF-forearm.L"))]].sum(1); s = np.flatnonzero((home == pn.index("torso")) & (a > .3) & (co[:, 2] < 1.25)); s2 = np.flatnonzero(np.isin(home, [pn.index("torso"), pn.index("leg.L")]) & (a > .1) & (co[:, 2] < 1.25))
    say(method=m, body_points_over_10pct_arm=len(s2), over_30=len(s), height_z=[round(float(co[i, 2]), 2) for i in s][:14], weight=[round(float(a[i]), 2) for i in s][:14], mm_to_arm_skin=[round(signed(ta, co[i]), 1) for i in s][:14])
