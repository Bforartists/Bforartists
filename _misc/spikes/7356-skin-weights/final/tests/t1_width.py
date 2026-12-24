# What it is: is the blend width proportional to the ring on other limbs than the prototype's tube (issue #7356 review):
#   automatic cube size, bone off centre, elliptic section, tapered, bent rest pose, short child, twist chain,
#   two rings on one bone. Must never: save .blend files.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
R = 0.25
F = (0.125, 0.25, 0.5, 0.75, 0.9, 1.0, 1.25, 1.5, 2.0, 3.0, 4.0, 6.0)

def limb(path, radius, seg=24, per=0.0125, squash=1.0, off=0.0):
    """Closed tube along a polyline of centres; radius is a function of arc length. Returns verts, faces, arc per vert."""
    path = np.array(path, float); d = np.linalg.norm(np.diff(path, axis=0), axis=1); S = np.concatenate([[0], np.cumsum(d)])
    s = np.linspace(0, S[-1], int(round(S[-1] / per)) + 1)
    c = np.stack([np.interp(s, S, path[:, k]) for k in range(3)], 1)
    # round the corner so that rings do not cross
    for _ in range(12): c[1:-1] = (c[:-2] + 2 * c[1:-1] + c[2:]) / 4
    t = np.gradient(c, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]
    up = np.array([0, 1.0, 0]); a = np.arange(seg) * 2 * np.pi / seg; V = []
    for ci, ti, si in zip(c, t, s):
        n = np.cross(ti, up); n /= np.linalg.norm(n)
        V += [ci + radius(si) * (np.cos(x) * up * squash + np.sin(x) * n) + off * up for x in a]
    F_ = [[r*seg+k, r*seg+(k+1) % seg, (r+1)*seg+(k+1) % seg, (r+1)*seg+k] for r in range(len(s)-1) for k in range(seg)]
    F_ += [list(range(seg))[::-1], [(len(s)-1)*seg+k for k in range(seg)]]
    V = np.array(V); q = np.array(F_[:-2]); vol = np.einsum("ij,ij->", V[q[:, 0]], np.cross(V[q[:, 1]], V[q[:, 2]]))+np.einsum("ij,ij->", V[q[:, 0]], np.cross(V[q[:, 2]], V[q[:, 3]]))
    if vol < 0: F_ = [f[::-1] for f in F_]
    return V, F_, np.repeat(s, seg), s

def chain(pts, names):
    arm = armature([(n, pts[i], pts[i+1]) for i, n in enumerate(names)])
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT")
    for i in range(1, len(names)):
        arm.data.edit_bones[names[i]].parent = arm.data.edit_bones[names[i-1]]; arm.data.edit_bones[names[i]].use_connect = True
    bpy.ops.object.mode_set(mode="OBJECT"); return arm

def width(s, w):    # 10 to 90 % of everything from this joint outwards, ring averages
    y = np.maximum.accumulate(w); return float(np.interp(.9, y + 1e-9*np.arange(len(y)), s) - np.interp(.1, y + 1e-9*np.arange(len(y)), s))

def run(label, path, joints, names, radius=lambda s: R, which=1, limbR=R, other=None, neutral=False, **kw):
    reset(); V, Fc, arc, s = limb(path, radius, **kw); ob = mesh("m", V, Fc); arm = chain(joints, names)
    ses = ring_heat.Session([ob], arm, {}); J = next(i for i, j in enumerate(ses.joints) if j["name"] == names[which])
    base = list(ses.radii); idx = [ses.names.index(n) for n in names]
    row = []
    for f in F:
        ses.radii = list(base); ses.radii[J] = f * base[J]
        if other: ses.radii[other[0]] = other[1] * base[other[0]]
        ses.resolve(); w = ses.weights()[:, idx][:, which:].sum(1); W = w.reshape(len(s), -1)
        # A bent limb: a plane cuts the sections near the corner at a slant, so read the two neutral lines only.
        ring = W[:, [0, W.shape[1] // 2]].mean(1) if neutral else W.mean(1)
        row.append(width(s, ring) / limbR)
    body = ses.joints[J]["body"]
    ref = [vh_ring.NATURAL_WIDTH * f * body / limbR for f in F]
    print("%-34s cube/R %.3f measured ring/R %.2f" % (label, ses.h / limbR, body / limbR)); print("   ring x  ", *["%6.3g" % f for f in F]); print("   width/R ", *["%6.2f" % v for v in row]); print("   promised", *["%6.2f" % v for v in ref], flush=True)
    return ses

X = lambda *x: [(a, 0, 0) for a in x]
if "chains" not in sys.argv:
    run("straight, default cube size", X(-2, 2), X(-2, 0, 2), "ab")
    run("straight, squashed 2:1", X(-2, 2), X(-2, 0, 2), "ab", squash=0.5)
    run("bone 0.5 R off centre", X(-2, 2), X(-2, 0, 2), "ab", off=0.5*R)
    run("tapered 1.5 R to 0.5 R", X(-2, 2), X(-2, 0, 2), "ab", radius=lambda s: R*(1.5 - s/4))
    p = [(-2, 0, 0), (0, 0, 0), (2*np.cos(np.radians(60)), 0, -2*np.sin(np.radians(60)))]
    run("rest pose bent 60 degrees", p, p, "ab", neutral=True)
    p = [(-2, 0, 0), (0, 0, 0), (0, 0, -2)]
    run("rest pose bent 90 degrees", p, p, "ab", neutral=True)
for L in (4, 2, 1, .5):
    run("child %g R long, then a long bone" % L, X(-2, 2), X(-2, 0, L*R, 2), "abc")
run("twist chain, 2 R apart (middle)", X(-2, 2), X(-2, -.5, 0, .5, 2), "abcd", which=2)
run("  same, neighbour ring at 3 x", X(-2, 2), X(-2, -.5, 0, .5, 2), "abcd", which=2, other=(0, 3.0))
