# What it is: shapes made to break the surface wall: slight overlap, holes, thick clothes, thin channels, extra faces (issue #7356).
# Must never: save .blend files or write outside the review folder.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
from shapes import ROOTBONE, chain, R
OFF = [(0, 0, 0), (0.25, 0.25, 0.25), (0.5, 0.5, 0.5), (0, 0.5, 0), (0, 0.25, 0.5)]
VAR = {"core": CORE, "surf": SURF} if WHICH == "orig" else {"fix": FIX, "gate": GATE, "full": FULL}

def two(parts_fn, gap, across, extra, deg=0, axis=(0, 0, 1), r=R):
    h = 2 * r / across; y = r + gap * h / 2
    v, f, lab = join(parts_fn(y, r))
    bones = ROOTBONE + chain("a", (-0.45, -y, 0), (0.45, -y, 0)) + chain("b", (-0.45, y, 0), (0.45, y, 0))
    res, w, names, pts = run(v, f, bones, h, extra, deg, axis)
    lab = lab % 2
    o = np.where(lab == 0, w[:, names.index("b")], w[:, names.index("a")])
    return 100 * o.mean(), 100 * (o > .1).mean(), res

def T(y, r, **k): return tube((-0.5, y, 0), (0.5, y, 0), r, **k)
def plain(y, r): return [T(-y, r), T(y, r)]
def opened(y, r): return [T(-y, r), T(y, r, caps=False)]                    # both ends open (a cut wrist)
def strip(side):                                                            # a row of faces along the tube missing
    def fn(y, r):
        v, f = T(y, r); p = np.array(v)
        keep = [q for q in f if len(q) > 4 or not (abs(p[q].mean(0)[2]) < 0.35 * r and (p[q].mean(0)[1] - y) * side > 0.5 * r)]
        return [T(-y, r), (v, keep)]
    return fn
def small_hole(y, r):
    v, f = T(y, r); p = np.array(v)
    c = [np.linalg.norm(p[q].mean(0) - (0, y - r, 0)) for q in f]; k = int(np.argmin(c)); return [T(-y, r), (v, f[:k] + f[k + 1:])]
def doubled(y, r): v, f = T(y, r); return [T(-y, r), (v + v, f + [[i + len(v) for i in q] for q in f])]
def diaphragm(y, r): v, f = T(y, r); return [T(-y, r), (v, f + [[k * 20 + s for s in range(20)] for k in (8, 16, 24, 32)])]
def lengthwise(y, r):                                                       # inner face along the whole tube (left over from a mirror)
    v, f = T(y, r); return [T(-y, r), (v, f + [[k * 20 + 5, k * 20 + 25, k * 20 + 35, k * 20 + 15] for k in range(40)])]

def sweep(name, fn, gap, across, extra, vn, **k):
    g = [two(fn, gap, across, dict(extra, grid_offset=o), **k) for o in OFF] + [two(fn, gap, across, extra, 7, **k), two(fn, gap, across, extra, 30, (1, 1, 1), **k)]
    m = [x[0] for x in g]
    say(case=name, variant=vn, gap=gap, across=across, worst=max(m), mean=float(np.mean(m)), fails_over_1pct="%d/%d" % (sum(x > 1 for x in m), len(m)),
        nearest=max(x[2]["points_from_nearest_cube"] for x in g), not_trusted=max(x[2]["walls"].get("lines_not_trusted", 0) for x in g))

def overlap():
    for gap in (0.0, -0.02, -0.03, -0.045, -0.06, -0.1, -0.2, -0.5, -1.0): 
        for vn, ex in VAR.items():
            if vn != "core": sweep("overlap", plain, gap, 6, ex, vn)
def eps():
    for e in (0.0, 0.005, 0.02, 0.1, 0.25):
        for gap in (0.0, 0.1, 0.5, -0.06, -0.2, -0.4): sweep("eps %g" % e, plain, gap, 6, dict(SURF, wall_eps=e), "surf" if WHICH == "orig" else "fix")
def holes():
    for vn, ex in VAR.items():
        for n, fn in (("ends open", opened), ("small hole at contact", small_hole), ("strip missing, far side", strip(1)), ("strip missing, at contact", strip(-1)),
                      ("doubled skin", doubled), ("cross walls inside", diaphragm), ("lengthwise wall inside", lengthwise)): sweep(n, fn, 0.3, 6, ex, vn)
def thin():
    for vn, ex in VAR.items():
        for ac in (2.0, 1.5, 1.0, 0.7):
            for gap in (0.1, 0.5): sweep("thin", plain, gap, ac, ex, vn)

def toes():
    """Three toes on a foot block, one toe bone in the middle toe: common in game and light rigs. The outer toes own no bone."""
    r = 0.08; h = 2 * r / 5
    for vn, ex in VAR.items():
        for gap in (0.3, 0.7, 1.5):
            st = 2 * r + gap * h; got = []
            for o in OFF:
                v, f, lab = join([box((-0.6, -st - r, -r), (0, st + r, r), 24)] + [tube((-0.06, y, 0), (0.4, y, 0), r, 16, 24) for y in (-st, 0, st)])
                res, w, names, pts = run(v, f, [("foot", (-0.55, 0, 0), (0, 0, 0), None, True), ("toe", (0, 0, 0), (0.38, 0, 0), "foot", True)], h, dict(ex, grid_offset=o))
                tip = pts[:, 0] > 0.2; got.append((w[tip & (lab == 2), 1].mean(), w[tip & (lab != 2), 1].mean(), w[tip & (lab != 2), 1].min()))
            g = np.array(got); say(case="toes with one bone", variant=vn, gap=gap, toe_weight_middle=g[:, 0].mean(), outer_mean=g[:, 1].mean(), outer_worst_offset=g[:, 1].min(), outer_min=g[:, 2].min())

def flips():
    from robust_cases import flipped
    for vn, ex in VAR.items():
        for k in ("all", "half"):
            m = [flipped(k, dict(ex, grid_offset=o), 0, (0, 0, 1), 0.3)["leak"] for o in OFF]; say(case="flipped " + k, variant=vn, worst=max(m), mean=float(np.mean(m)))

def cloth_weights(parts, bones, h, ex, lab_skin=0):
    v, f, lab = join(parts); res, w, names, pts = run(v, f, bones, h, ex)
    x = pts[:, 0]; b = w[:, names.index("b")]
    o = np.argsort(x[lab == lab_skin]); sx = np.round(x[lab == lab_skin][o], 5); u, inv = np.unique(sx, return_inverse=True)
    sw = np.bincount(inv, b[lab == lab_skin][o]) / np.bincount(inv)
    d = np.abs(b[lab == 1] - np.interp(x[lab == 1], u, sw)); far = x[lab == 1] > 0.15
    return res, d, b[lab == 1][far].mean(), np.interp(x[lab == 1][far], u, sw).mean()

def solid_sleeve(r_in, r_out, x0=-0.4, x1=0.4, n=32):
    """closed garment with thickness; r_in(x), r_out(x)"""
    xs = np.linspace(x0, x1, n + 1); a = np.arange(20) * 2 * np.pi / 20; v, f = [], []
    for rr in (r_out, r_in):
        for x in xs: v += [(x, rr(x) * np.cos(t), rr(x) * np.sin(t)) for t in a]
    m = 20 * (n + 1)
    for k in range(n):
        for s in range(20):
            p, q = k * 20 + s, k * 20 + (s + 1) % 20
            f.append([p, p + 20, q + 20, q][::-1]); f.append([m + p, m + p + 20, m + q + 20, m + q])
    for s in range(20):
        p, q = s, (s + 1) % 20
        f.append([p, q, m + q, m + p][::-1]); p += n * 20; q += n * 20; f.append([p, q, m + q, m + p])
    e = {}                                      # check: every edge used once each way
    for q in f:
        for i, j in zip(q, q[1:] + q[:1]): e[(i, j)] = e.get((i, j), 0) + 1
    assert all(c == 1 and (j, i) in e for (i, j), c in e.items())
    if volume_heat.vh_walls.orientation(np.array([[v[q[0]], v[q[i]], v[q[i + 1]]] for q in f for i in (1, 2)])) < 0: f = [q[::-1] for q in f]
    return v, f

def garment():
    h = 2 * R / 6
    bones = [("a", (-0.5, 0, 0), (0, 0, 0), None, True), ("b", (0, 0, 0), (0.5, 0, 0), "a", True)]
    skin = tube((-0.5, 0, 0), (0.5, 0, 0), R)
    for gap in (0.3, 0.6, 1.0, 2.0):
        for kind in ("free all round", "touches skin only at the upper end"):
            pinch = (lambda x: R - 0.3 * h if x < -0.3 else R + gap * h) if kind[0] == "t" else (lambda x: R + gap * h)
            for vn, ex in VAR.items():
                res, d, far, want = cloth_weights([skin, solid_sleeve(pinch, lambda x: R + (gap + 1.2) * h)], bones, h, ex)
                say(case="thick sleeve, " + kind, gap=gap, variant=vn, diff_mean=d.mean(), diff_max=d.max(), forearm_weight_on_lower_sleeve=float(far), skin_there=float(want), nearest=res["points_from_nearest_cube"], unheated=res["cubes_unheated"])

def channel():
    """An ear or a pleat: a bent thin plate (half tube), closed, thinner than a cube, two bones along it."""
    for vn, ex in VAR.items():
        for thick in (0.3, 0.6, 1.2):
            for inner in (0.6, 1.5, 3.0):
                h = 0.02; n = 40; a = np.linspace(0, np.pi, 13); xs = np.linspace(-0.4, 0.4, n + 1); v, f = [], []
                for r in (inner * h + thick * h, inner * h):
                    for x in xs: v += [(x, r * np.cos(t), r * np.sin(t)) for t in a]
                m = 13 * (n + 1)
                for k in range(n):
                    for s in range(12):
                        p = k * 13 + s; f += [[p, p + 13, p + 14, p + 1][::-1], [m + p, m + p + 13, m + p + 14, m + p + 1]]
                    for s, fl in ((0, 0), (12, 1)):
                        p = k * 13 + s; q = [p, p + 13, m + p + 13, m + p]; f.append(q[::-1] if fl else q)
                for k, fl in ((0, 0), (n, 1)):
                    for s in range(12):
                        p = k * 13 + s; q = [p, m + p, m + p + 1, p + 1]; f.append(q[::-1] if fl else q)
                if volume_heat.vh_walls.orientation(np.array([[v[q[0]], v[q[i]], v[q[i + 1]]] for q in f for i in (1, 2)])) < 0: f = [q[::-1] for q in f]
                z = (inner + thick) * h * 0.95
                bones = [("a", (-0.4, 0, z), (0, 0, z), None, True), ("b", (0, 0, z), (0.4, 0, z), "a", True)]
                out = []
                for o in OFF:
                    res, w, names, pts = run(v, f, bones, h, dict(ex, grid_offset=o)); b = w[:, 1]; x = pts[:, 0]
                    ring = np.round((x + 0.4) / 0.02).astype(int); spread = max(np.ptp(b[ring == k]) for k in range(n + 1))
                    out.append((spread, res["points_from_nearest_cube"], res["cubes_unheated"]))
                out = np.array(out)
                say(case="thin channel", variant=vn, thick=thick, inner_radius=inner, ring_spread_worst=out[:, 0].max(), ring_spread_mean=out[:, 0].mean(), nearest_worst=out[:, 1].max(), points=len(v), unheated=out[:, 2].max())

for a in (args() if __name__ == "__main__" else ()):
    print("==", a, flush=True); globals()[a]()
