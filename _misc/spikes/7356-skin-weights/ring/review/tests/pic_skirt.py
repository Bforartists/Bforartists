# What it is: picture of the skirt, today / one body / copy from skin. From: one body against copy from skin on clothes the prototype did not try (issue #7356 review): tight shirt,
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

import draw
v, f = clothes["skirt"]; n0 = len(co); ct = np.array([(q[0], q[i], q[i+1]) for q in f for i in (1, 2)])+n0; T_ = np.vstack([c.tris, ct]); imgs = []
for how in ("today", "one body", "copy from skin"):
    reset(); arm = SK.build_armature(c.bones); ms = [mesh("skin", co, c.faces), mesh("cloth", v, f)]
    if how == "today": auto_weights(ms, arm)
    else: ring_heat.compute_weights(ms, arm, {} if how == "one body" else dict(clothes=["cloth"]))
    W_ = normalised(read_weights(ms, c.names)); vi, bi = np.nonzero(W_ > 0); q = PS.skin(np.vstack([co, v]), (vi, bi, W_[vi, bi]), PS.transforms(c.bones, c.poses["hip90"], 1.0))
    legs = [i for i, n in enumerate(c.names) if ".L" in n and ("thigh" in n or "shin" in n)]; col = draw.heat(W_[:, legs].sum(1)); col[:n0] = np.array([200, 200, 200]) if col.max() > 1.5 else .78
    keep = T_[(q[T_][:, :, 2] < hipz+.35).all(1)]; u = np.unique(keep); m = np.full(len(q), -1); m[u] = np.arange(len(u)); im = draw.render(q[u], m[keep], col[u], "front", 420); draw.text(im, 4, 4, how); imgs.append(im)
h = max(i.shape[0] for i in imgs); w = max(i.shape[1] for i in imgs); draw.png(os.path.join(ROOT, "out", "skirt_hip90.png"), draw.side_by_side(*[np.pad(i, ((0, h-i.shape[0]), (0, w-i.shape[1]), (0, 0)), constant_values=255) for i in imgs]))
