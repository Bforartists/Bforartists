# What it is: own rebuild of two extra cases (#7356 review): tubes pushed together, thick sleeve joined at the top; and
#   when the crossing warning speaks. Must never: save files. usage: cross.py tubes|sleeve|warn
import os, sys
REV = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FINAL = os.path.dirname(REV)
sys.path.insert(0, os.path.join(FINAL, "methods"))
import bpy, numpy as np
import volume_weights as VW, controls
from mathutils import Matrix, Vector
def rot(deg, ax): return np.array(Matrix.Rotation(np.radians(deg), 3, Vector(ax).normalized()))
I = np.eye(3); PLACES = [((0,)*3, I), ((.25,)*3, I), ((.5,)*3, I), ((0, .5, 0), I), ((0, .25, .5), I), ((0,)*3, rot(7, (0, 0, 1))), ((0,)*3, rot(30, (1, 1, 1)))]
def tube(x0, x1, y, r, seg=20, n=50):
    t = np.arange(seg) * 2 * np.pi / seg; v = np.array([(x, y + r * np.cos(a), r * np.sin(a)) for x in np.linspace(x0, x1, n + 1) for a in t])
    f = [[(k+1)*seg+s, k*seg+s, k*seg+(s+1) % seg, (k+1)*seg+(s+1) % seg][::-1] for k in range(n) for s in range(seg)]
    f += [list(range(seg)), [n*seg+s for s in range(seg)][::-1]]
    return fix(v, f)
def fix(v, f):
    vol = sum(v[q[0]] @ np.cross(v[q[i]], v[q[i+1]]) for q in f for i in range(1, len(q)-1)); return v, ([q[::-1] for q in f] if vol < 0 else f)
def scene(objs, bones, m):
    bpy.ops.wm.read_factory_settings(use_empty=True); out = []
    for v, f in objs:
        me = bpy.data.meshes.new("m"); me.from_pydata((v @ m.T).tolist(), [], f); me.update(); ob = bpy.data.objects.new("m", me); bpy.context.scene.collection.objects.link(ob); out.append(ob)
    ad = bpy.data.armatures.new("a"); arm = bpy.data.objects.new("a", ad); bpy.context.scene.collection.objects.link(arm); bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for n, h, t, p, _ in bones:
        e = ad.edit_bones.new(n); e.head, e.tail = m @ np.array(h, float), m @ np.array(t, float)
        if p: e.parent = ad.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    for n, *_, d in bones: ad.bones[n].use_deform = d
    bpy.context.view_layer.update(); return out, arm
def two(d):      # d > 0: pushed in by d metres; below 0: a gap
    r = .045; y = r - d / 2; a, b = tube(-.25, .25, -y, r), tube(-.25, .25, y, r)
    v = np.vstack([a[0], b[0]]); f = a[1] + [[i + len(a[0]) for i in q] for q in b[1]]
    return (v, f), [("root", (-.35, 0, 0), (-.27, 0, 0), None, False), ("a", (-.225, -y, 0), (.225, -y, 0), "root", True), ("b", (-.225, y, 0), (.225, y, 0), "root", True)]
def go(objs, arm, **o):
    r = VW.compute_weights(objs if len(objs) > 1 else objs[0], arm, o); names = [b.name for b in arm.data.bones if b.use_deform]
    w = controls.read_groups(objs, names); return w / np.maximum(w.sum(1, keepdims=True), 1e-20), names, r
what = sys.argv[-1]
if what == "tubes":
    for d in (.001, .002, .005):
        L = []
        for s, m in PLACES:
            g, bones = two(d); obs, arm = scene([g], bones, m); span = np.ptp(g[0] @ m.T, axis=0).max()
            w, n, r = go(obs, arm, grid_offset=s, resolution=span / .0055); half = len(w) // 2
            L.append((100 * np.r_[w[:half, n.index("b")], w[half:, n.index("a")]].mean(), r["crossing"]["places"]))
        print("pushed in %g mm: leak mean %.1f worst %.1f; crossing warning places per run %s" % (d * 1000, np.mean([x[0] for x in L]), max(x[0] for x in L), [x[1] for x in L]), flush=True)
if what == "warn":
    for d in (-.001, -.0001, 0., .00001, .0001, .001):
        L = []
        for s, m in PLACES[:1] + PLACES[5:]:
            g, bones = two(d); obs, arm = scene([g], bones, m); span = np.ptp(g[0] @ m.T, axis=0).max()
            w, n, r = go(obs, arm, resolution=span / .0055); half = len(w) // 2
            L.append("%d places %d pairs leak %.2f %%" % (r["crossing"]["places"], r["crossing"]["face_pairs"], 100 * np.r_[w[:half, n.index("b")], w[half:, n.index("a")]].mean()))
        print("overlap %6g mm (as built, turn 7, turn 30): %s" % (d * 1000, " | ".join(L)), flush=True)
if what == "sleeve":
    r, L, th = .04, .3, .008
    for gap in (.002, .005, .02):
        out = {}
        for joined in (True, False):
            for opt in ((), ("m.001",)):
                for s, m in (PLACES[0], PLACES[2], PLACES[6]):
                    sv, sf = tube(-L, L, 0, r, 20, 60); xs = np.linspace(-.24, .24, 41); t = np.arange(20) * 2 * np.pi / 20
                    rad = lambda x: r - .002 if joined and x < -.2 else r + gap
                    v = np.array([(x, (rad(x) + e) * np.cos(a), (rad(x) + e) * np.sin(a)) for e in (th, 0) for x in xs for a in t]); M = 41 * 20; f = []
                    for k in range(40):
                        for q in range(20):
                            p, z = k * 20 + q, k * 20 + (q + 1) % 20; f += [[p, p + 20, z + 20, z], [M + z, M + z + 20, M + p + 20, M + p]]
                    for q in range(20):
                        p, z = q, (q + 1) % 20; f += [[M + p, p, z, M + z], [M + z + 800, z + 800, p + 800, M + p + 800]]
                    cv, cf = fix(v, f)
                    obs, arm = scene([(sv, sf), (cv, cf)], [("a", (-L, 0, 0), (0, 0, 0), None, True), ("b", (0, 0, 0), (L, 0, 0), "a", True)], m)
                    w, n, rep = go(obs, arm, grid_offset=s, clothes=list(opt)); low = w[len(sv):][cv[:, 0] > .09][:, n.index("b")]
                    out.setdefault(("joined" if joined else "free") + (" copy" if opt else ""), []).append((round(100 * float(low.mean()), 1), rep["crossing"]["places"]))
        print("sleeve gap %g mm: forearm %% on lower sleeve, warning places: %s" % (gap * 1000, out), flush=True)
