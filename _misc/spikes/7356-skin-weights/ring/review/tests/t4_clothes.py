# What it is: one body against copy from skin on clothes the prototype did not try (issue #7356 review): tight shirt,
#   loose sleeve, skirt, hood. Same body, same poses. Must never: save .blend files. usage: t4_clothes.py [scale]
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from realcommon import *
from mathutils.bvhtree import BVHTree
SC = float(sys.argv[-1]) if sys.argv[-1].replace(".", "").isdigit() else 1.0
c = Case("biped_light"); B = {b["name"]: (np.array(b["head"]), np.array(b["tail"])) for b in c.bones}; co = c.co
P = lambda n, k=0: B["DEF-" + n][k]
def lathe(centres, rx, ry, U, V, seg=32):
    """Open tube of ellipses, outward faces. centres n x 3, half axes per ring along U and V."""
    a = np.arange(seg)*2*np.pi/seg; v = np.concatenate([ci + x*np.cos(a)[:, None]*U + y*np.sin(a)[:, None]*V for ci, x, y in zip(centres, rx, ry)])
    n = len(centres); f = [[r*seg+k, r*seg+(k+1) % seg, (r+1)*seg+(k+1) % seg, (r+1)*seg+k] for r in range(n-1) for k in range(seg)]
    q = f[0]; nrm = np.cross(v[q[1]]-v[q[0]], v[q[2]]-v[q[0]])
    if nrm @ (v[q[0]]-centres[0]) < 0: f = [g[::-1] for g in f]
    return v, f
def slab(z, dz, xmax):
    p = co[(np.abs(co[:, 2]-z) < dz) & (np.abs(co[:, 0]) < xmax)]; return np.abs(p[:, 0]).max(), (p[:, 1].max()-p[:, 1].min())/2, (p[:, 1].max()+p[:, 1].min())/2
hipz, kneez, chestz = P("spine")[2], P("shin.L")[2], P("spine.003", 1)[2]; X, Y, Z = np.eye(3)
clothes = {}
# skirt: fits the hips, twice as wide at the knee
w, d, my = slab(hipz, .06, .4); zz = np.linspace(hipz+.03, kneez, 30); t = np.linspace(0, 1, 30)
clothes["skirt"] = lathe([np.array([0, my, z]) for z in zz], w*(1.08+.7*t), d*(1.12+1.4*t), X, Y)
# loose sleeve: from mid upper arm to the wrist, 2.2 arm radii wide at the end
A, E, W = P("upper_arm.L"), P("forearm.L"), P("hand.L"); path = np.array([A+(E-A)*k for k in np.linspace(.35, 1, 12)]+[E+(W-E)*k for k in np.linspace(.08, .95, 14)])
from mathutils.bvhtree import BVHTree as T
tree = T.FromPolygons(co.tolist(), c.tris.tolist()); near = lambda p: tree.find_nearest(Vector(p))[3]
r = near((A+E)/2); ax = (W-A)/np.linalg.norm(W-A); U = np.cross(ax, Y); U /= np.linalg.norm(U); VV = np.cross(ax, U); k = np.linspace(1.35, 3.0, len(path))
clothes["loose sleeve"] = lathe(path, r*k, r*k, U, VV, 24)
tv, tf = lathe(path, r*k, r*k, U, VV, 24)          # tight: 5 mm above the skin, found by a straight ray from the bone
for i, q in enumerate(tv):
    o_ = path[i // 24]; dr = (q-o_)/np.linalg.norm(q-o_); h_ = tree.ray_cast(Vector(o_), Vector(dr)); tv[i] = o_ + dr*(min(h_[3] or r, 2*r)+.005)
clothes["tight sleeve"] = (tv, tf)
# hood: open shell round the head and neck, 1.35 times the head
nk, top = P("spine.006", 0), P("spine.006", 1); hd = co[co[:, 2] > nk[2]]; hc = (hd.min(0)+hd.max(0))/2; hr = np.ptp(hd, axis=0)/2
th = np.linspace(.12, .86*np.pi, 22); clothes["hood"] = lathe([hc+Z*np.cos(a)*hr[2]*1.3 for a in th], hr[0]*1.35*np.sin(th), hr[1]*1.35*np.sin(th), X, Y)
print("body", c.height, {k: len(v[0]) for k, v in clothes.items()}, "scale", SC)
posesets = {"skirt": ["hip90", "knee90", "stress_crouch"], "loose sleeve": ["elbow90", "arm_up90", "arm_forward90"], "tight sleeve": ["elbow90", "arm_up90", "arm_forward90"], "hood": ["neck45", "spine_bend90", "spine_twist90"]}
def signed(body, q):
    tr = T.FromPolygons(body.tolist(), c.tris.tolist()); o = np.zeros(len(q))
    for i, x in enumerate(q):
        h, n, _, dd = tr.find_nearest(Vector(x)); o[i] = dd if (Vector(x)-h).dot(n) >= 0 else -dd
    return o
skin_alone = None
for name, (v, f) in clothes.items():
    if SC != 1 and name == "hood": continue
    ed = np.array(sorted({tuple(sorted(e)) for q in f for e in zip(q, q[1:]+q[:1])})); n0 = len(co); rest = signed(co, v)
    print("== %s, gap to skin median %.0f mm max %.0f mm, starts under skin %d of %d" % (name, 1000*np.median(rest), 1000*rest.max(), (rest < 0).sum(), len(v)))
    for how in ("today", "one body", "copy"):
        reset(); bones = [dict(b, head=[x*SC for x in b["head"]], tail=[x*SC for x in b["tail"]]) for b in c.bones]
        arm = SK.build_armature(bones); ms = [mesh("skin", co*SC, c.faces), mesh("cloth", v*SC, f)]; t0 = time.perf_counter()
        if how == "today": auto_weights(ms, arm)
        else: ring_heat.compute_weights(ms, arm, {} if how == "one body" else dict(clothes=["cloth"]))
        sec = time.perf_counter()-t0; W_ = normalised(read_weights(ms, c.names)); cw = W_[n0:]
        tv = np.abs(cw[ed[:, 0]]-cw[ed[:, 1]]).sum(1)/2; row = []
        for ps in posesets[name]:
            if ps not in c.poses: continue
            vi, bi = np.nonzero(W_ > 0); q = PS.skin(np.vstack([co, v]), (vi, bi, W_[vi, bi]), PS.transforms(c.bones, c.poses[ps], 1.0))
            g = signed(q[:n0], q[n0:]); L0 = np.linalg.norm(v[ed[:, 0]]-v[ed[:, 1]], axis=1); L = np.linalg.norm(q[n0:][ed[:, 0]]-q[n0:][ed[:, 1]], axis=1)
            row.append("%s under skin %d (worst %.0f mm) stretch p99 %.2f max %.2f" % (ps, ((g < -.001) & (rest > .001)).sum(), -1000*min(g.min(), 0), np.quantile(L/L0, .99), (L/L0).max()))
        if how == "copy" and skin_alone is None: skin_alone = W_[:n0]
        extra = "" if skin_alone is None or how != "one body" else " skin points changed >0.1 by the cloth: %d (max %.2f)" % ((np.abs(W_[:n0]-skin_alone).sum(1)/2 > .1).sum(), (np.abs(W_[:n0]-skin_alone).sum(1)/2).max())
        print("  %-9s %5.0fs no weight %d, worst step along cloth %.2f p99 %.2f;%s | %s" % (how, sec, (cw.sum(1) < .5).sum(), tv.max(), np.quantile(tv, .99), extra, " | ".join(row)), flush=True)
