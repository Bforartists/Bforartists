# What it is: the joint ring on a two bone tube (issue #7356): blend width per radius for each candidate
#   formulation, today's width for comparison, and the shape of a 90 degree bend.
# Must never: save .blend files.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import draw, metrics

PICS = os.path.join(ROOT, "pics")
RADII = (0.125, 0.25, 0.5)
OUT = {}


def two_bone(radius=0.25, rings=160, length=4.0):
    reset()
    v, f = tube((-length / 2, 0, 0), (length / 2, 0, 0), radius, 24, rings)
    ob = mesh("tube", v, f)
    arm = armature([("a", (-length / 2, 0, 0), (0, 0, 0)), ("b", (0, 0, 0), (length / 2, 0, 0))])
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    arm.data.edit_bones["b"].parent = arm.data.edit_bones["a"]
    arm.data.edit_bones["b"].use_connect = True
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob, arm


def profile(w, pts):
    x = np.round(pts[:, 0], 5)
    keep = np.abs(x) < 1.999
    u = np.unique(x[keep])
    return u, np.array([w[x == k, 1].mean() for k in u])


def width(x, y):
    return float(np.interp(0.9, y, x) - np.interp(0.1, y, x))


def shape(ob, arm, w_write=None):
    """Bend b by 90 degrees: volume kept, worst edges near the joint."""
    ob.data.calc_loop_triangles()
    tris = np.array([t.vertices[:] for t in ob.data.loop_triangles])
    rest = metrics.evaluated(ob)
    v0 = metrics.volume(rest, tris)
    metrics.bend(arm, "b", 90, (0, 1, 0))
    posed = metrics.evaluated(ob)
    r = metrics.stretch(rest, posed, metrics.edges_of([ob]), np.abs(rest[:, 0]) < 0.8)
    metrics.reset_pose(arm)
    return dict(volume_kept=metrics.volume(posed, tris) / v0, stretch_max=r["stretch_max"],
                squash_min=r["squash_min"], worst_edge_p95=r["worst_edge_p95"]), posed, tris


def today(radius):
    ob, arm = two_bone(radius)
    auto_weights([ob], arm)
    pts = np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
    w = normalised(read_weights([ob], ["a", "b"]))
    x, y = profile(w, pts)
    s, posed, tris = shape(ob, arm)
    return dict(width=width(x, y), **s), (x, y), (posed, tris, w)


def session(radius, ring=False, **opt):
    ob, arm = two_bone(radius)
    s = ring_heat.Session([ob], arm, dict(ring=ring, radii="measure", resolution=int(round(4 / radius * 8)), **opt))
    return ob, arm, s


def measure(ob, arm, s, field=None, w=None):
    w = s.weights(field) if w is None else w
    x, y = profile(w, s.points + 0)
    if w_write_allowed:
        s.write(w)
    sh, posed, tris = shape(ob, arm)
    far = np.abs(s.points[:, 0])[(np.minimum(w[:, 0], w[:, 1]) > 0.02)]
    return dict(width=width(x, y), reach=float(far.max()) if len(far) else 0.0,
                monotonic=bool((np.diff(y) > -2e-3).all()), mid=float(np.interp(0, x, y)), **sh), (x, y)


w_write_allowed = True


def solve(s, K, g, fixed, known):
    """Plain solve with given local terms, held set and held values."""
    out = known.copy()
    vh_ring.solve_columns(s.cubes, s.heated & ~fixed, out, K, g, [0, 1], None)
    return out


# ---- candidates. Each returns a field for one parameter value ----

def cand_screen(s, R, length):
    near = np.linalg.norm(s.centres, axis=1) < 8 * R
    K = np.where(near, (s.h / length) ** 2, 0).astype(np.float32)
    g = s.w0.copy()
    side = np.clip(s.centres[:, 0] / s.h + 0.5, 0, 1)
    g[near, 1], g[near, 0] = side[near], 1 - side[near]
    return solve(s, K, g, s.fixed, s.known)


def cand_release(s, R, gap):
    fixed = s.fixed & ~(np.linalg.norm(s.centres, axis=1) < gap)
    return solve(s, np.zeros(s.cubes.n, np.float32), s.known, fixed, s.known)


def cand_thick(s, R, gap, alpha=0.8):
    """Held body around each bone (radius alpha * R), let go within `gap` of the joint plane."""
    rad = np.hypot(s.centres[:, 1], s.centres[:, 2])
    held = (rad < alpha * R) & (np.abs(s.centres[:, 0]) >= max(gap, 0))
    known = np.zeros_like(s.known)
    known[held, 1] = s.centres[held, 0] > 0
    known[held, 0] = s.centres[held, 0] <= 0
    return solve(s, np.zeros(s.cubes.n, np.float32), known, held, known)


def cand_conduct(s, R, factor):
    """Links within one radius of the joint plane conduct `factor` times as much."""
    w = s.cubes.w.copy()
    near = np.abs(s.centres[:, 0]) < R
    s.cubes.w[near] *= factor
    for d in range(6):                                   # keep the matrix symmetric
        other = s.cubes.nb[:, d]
        i = np.flatnonzero((other < s.cubes.n) & near)
        s.cubes.w[other[i], d ^ 1] = s.cubes.w[i, d]
    out = solve(s, np.zeros(s.cubes.n, np.float32), s.known, s.fixed, s.known)
    s.cubes.w = w
    return out


def cand_gamma(s, R, gamma):
    """Read-back only: per joint sharpening of the split, the pair's share unchanged."""
    w = s.weights(s.w0).copy()
    share = w[:, 0] + w[:, 1]
    t = w[:, 1] / np.maximum(share, 1e-20)
    t = t ** gamma / np.maximum(t ** gamma + (1 - t) ** gamma, 1e-20)
    return np.stack([share * (1 - t), share * t], 1)


def main():
    OUT["today"], OUT["natural"] = {}, {}
    for R in (0.0625, 0.125, 0.25, 0.5):
        r, _, _ = today(R)
        r["width_over_radius"] = r["width"] / R
        OUT["today"][R] = r
        ob, arm, s = session(R)
        m, _ = measure(ob, arm, s, s.w0)
        m["width_over_radius"] = m["width"] / R
        m["cube"] = s.h
        m["body_radius"] = s.joints[0]["body"]
        OUT["natural"][R] = m
    sweeps = {"screen": [v for v in (0.06, 0.12, 0.25, 0.5, 1.0, 2.0, 4.0)],          # length / R
              "release": [0.0, 0.25, 0.5, 1.0, 2.0, 3.0],                              # gap / R
              "thick": [0.0, 0.25, 0.5, 1.0, 2.0, 3.0],                                # gap / R
              "conduct": [0.03, 0.2, 1.0, 5.0, 30.0],
              "gamma": [0.35, 0.6, 1.0, 1.7, 3.0, 6.0]}
    for R in RADII:
        for name, values in sweeps.items():
            ob, arm, s = session(R)
            fn = globals()["cand_" + name]
            for v in values:
                arg = v * R if name in ("screen", "release", "thick") else v
                if name == "gamma":
                    m, _ = measure(ob, arm, s, w=fn(s, R, arg))
                else:
                    m, _ = measure(ob, arm, s, fn(s, R, arg))
                m["width_over_radius"] = m["width"] / R
                m["reach_over_radius"] = m.pop("reach") / R
                OUT.setdefault(name, {}).setdefault(R, {})[v] = m
                print(name, R, v, {k: round(float(q), 3) for k, q in m.items()}, flush=True)
    for k in ("today", "natural"):
        for R, m in OUT[k].items():
            print(k, R, {a: round(float(b), 3) for a, b in m.items()})
    save_json("tube_candidates.json", OUT)


main()
