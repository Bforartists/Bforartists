# What it is: tests on simple shapes with known answers (issue #7356).
# Must never: save .blend files.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import draw, metrics

PICS = os.path.join(ROOT, "pics")
ONLY = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = {}


def run(obs, arm, **opt):
    res = volume_heat.compute_weights(obs, arm, {"keep": True, **opt})
    return res, res["_data"]


def two_bone(length=4.0, radius=0.25, rings=80, faces_filter=None, caps=True):
    reset()
    v, f = tube((-length / 2, 0, 0), (length / 2, 0, 0), radius, 24, rings, caps)
    if faces_filter:
        f = [face for face in f if not faces_filter(np.mean([v[i] for i in face], 0))]
    ob = mesh("tube", v, f)
    arm = armature([("a", (-length / 2, 0, 0), (0, 0, 0)), ("b", (0, 0, 0), (length / 2, 0, 0))])
    return ob, arm


def profile(data, pts):
    """Weight of bone b per ring along the tube."""
    w = data if isinstance(data, np.ndarray) else data["weights"]
    x = np.round(pts[:, 0], 5)
    u = np.unique(x)
    return u, np.array([w[x == k, 1].mean() for k in u])


def blend_width(x, y, lo=0.1, hi=0.9):
    return float(np.interp(hi, y, x) - np.interp(lo, y, x))


def test_tube():
    series, rows = [], {}
    for res_n in (32, 64, 128):
        ob, arm = two_bone()
        res, d = run(ob, arm, resolution=res_n)
        x, y = profile(d, d["points"])
        series.append(("cubes %d" % res_n, x, y, False))
        rows[res_n] = {"seconds": res["seconds"], "cubes": res["cubes"], "width_10_90": blend_width(x, y),
                       "mid": float(np.interp(0, x, y)), "sum_error": res["cube_sum_error_max"],
                       "monotonic": bool((np.diff(y) > -1e-3).all())}
    ob, arm = two_bone()
    auto_weights([ob], arm)
    pts = np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
    w = normalised(read_weights([ob], ["a", "b"]))
    x, y = profile(w, pts)
    series.append(("today auto", x, y, False))
    rows["auto"] = {"width_10_90": blend_width(x, y), "mid": float(np.interp(0, x, y))}
    draw.plot(os.path.join(PICS, "tube_ramp.png"), series, "x along tube", "weight b", title="two bone tube radius 0.25")
    for r, rad in (("r0125", 0.125), ("r05", 0.5)):
        ob, arm = two_bone(radius=rad)
        res, d = run(ob, arm, resolution=128)
        x, y = profile(d, d["points"])
        rows[r] = {"radius": rad, "width_10_90": blend_width(x, y)}
    return rows


def test_sharpness():
    series, rows = [], {}
    near = None
    for p in (0.5, 1.0, 2.0, 4.0):
        ob, arm = two_bone(rings=48)
        arm_bones = arm
        res, d = run(ob, arm, resolution=96, sharpness=p)
        x, y = profile(d, d["points"])
        series.append(("sharpness %g" % p, x, y, False))
        rows[p] = dict(bent(ob, arm, d["tris"], d["points"]), width_10_90=blend_width(x, y),
                       sum_error=float(np.abs(d["weights"].sum(1) - 1).max()))
    draw.plot(os.path.join(PICS, "sharpness_ramp.png"), series, "x along tube", "weight b", title="one sharpness control")
    ob, arm = two_bone(rings=48)
    auto_weights([ob], arm)
    ob.data.calc_loop_triangles()
    tris = np.array([t.vertices[:] for t in ob.data.loop_triangles])
    pts = np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
    rows["auto"] = bent(ob, arm, tris, pts, "auto")
    imgs = []
    for p in (0.5, 1.0, 4.0, "auto"):
        ob, arm = two_bone(rings=48)
        if p == "auto":
            auto_weights([ob], arm)
            w = read_weights([ob], ["a", "b"])
        else:
            res, d = run(ob, arm, resolution=96, sharpness=p)
            w = d["weights"]
        ob.data.calc_loop_triangles()
        tris = np.array([t.vertices[:] for t in ob.data.loop_triangles])
        metrics.bend(arm, "b", 90, (0, 1, 0))
        posed = metrics.evaluated(ob)
        img = draw.render(posed, tris, draw.heat(w[:, 1]), "front", 420)
        draw.text(img, 6, 6, str(p) if p == "auto" else "sharp %g" % p)
        imgs.append(img)
    draw.png(os.path.join(PICS, "sharpness_elbow.png"), draw.side_by_side(*imgs))
    return rows


def bent(ob, arm, tris, pts, label=""):
    rest = metrics.evaluated(ob)
    v0 = metrics.volume(rest, tris)
    metrics.bend(arm, "b", 90, (0, 1, 0))
    posed = metrics.evaluated(ob)
    out = metrics.stretch(rest, posed, metrics.edges_of([ob]), np.abs(pts[:, 0]) < 0.6)
    out["volume_kept"] = metrics.volume(posed, tris) / v0
    metrics.reset_pose(arm)
    return out


def two_tubes(gap, radius=0.1, length=1.0):
    reset()
    y = radius + gap / 2
    a = tube((-length / 2, -y, 0), (length / 2, -y, 0), radius, 24, 40)
    b = tube((-length / 2, y, 0), (length / 2, y, 0), radius, 24, 40)
    ob = mesh("pair", *join(a, b))
    arm = armature([("a", (-length / 2 + 0.05, -y, 0), (length / 2 - 0.05, -y, 0)),
                    ("b", (-length / 2 + 0.05, y, 0), (length / 2 - 0.05, y, 0))])
    return ob, arm, len(a[0])


def leak(w, n):
    other = np.concatenate([w[:n, 1], w[n:, 0]])
    return {"mean": float(other.mean()), "max": float(other.max()), "points_over_10pc": float((other > 0.1).mean())}


def test_pair():
    rows = []
    radius = 0.1
    for gap in (0.0, 0.005, 0.01, 0.02, 0.05, 0.1):
        for res_n in (32, 64, 128, 192):
            for rule in ("touch", "centre"):
                ob, arm, n = two_tubes(gap)
                res, d = run(ob, arm, resolution=res_n, solid_rule=rule)
                h = res["cube_size"]
                rows.append(dict(method="volume", rule=rule, gap=gap, resolution=res_n, cube=h, gap_in_cubes=gap / h,
                                 cubes_across=2 * radius / h, seconds=res["seconds"],
                                 raw=leak(normalised(d["raw"]), n), final=leak(d["weights"], n)))
        ob, arm, n = two_tubes(gap)
        sec = auto_weights([ob], arm)
        rows.append(dict(method="auto", gap=gap, seconds=sec, final=leak(normalised(read_weights([ob], ["a", "b"])), n),
                         unweighted=int((read_weights([ob], ["a", "b"]).sum(1) < 1e-6).sum())))
    series = []
    for res_n in (32, 64, 128, 192):
        r = [q for q in rows if q["method"] == "volume" and q["rule"] == "touch" and q["resolution"] == res_n]
        series.append(("cubes %d" % res_n, [q["gap"] for q in r], [q["final"]["mean"] * 100 for q in r], False))
    r = [q for q in rows if q["method"] == "auto"]
    series.append(("today auto", [q["gap"] for q in r], [q["final"]["mean"] * 100 for q in r], False))
    draw.plot(os.path.join(PICS, "pair_leak.png"), series, "gap between tubes radius 0.1", "leak %",
              title="weight leaking into the other tube", size=(900, 520))
    return rows


def test_holes():
    rows = {}
    def band(c, width, angle):
        return abs(c[0] - 0.5) < width and np.arctan2(c[2], c[1]) % (2 * np.pi) < angle
    cases = {
        "closed": (None, True),
        "one_face": (lambda c: band(c, 0.03, 0.27), True),
        "window": (lambda c: band(c, 0.3, 1.6), True),
        "half_side": (lambda c: band(c, 0.7, 3.2), True),
        "open_ends": (None, False),
        "open_ends_window": (lambda c: band(c, 0.3, 1.6), False),
    }
    ref = None
    for name, (filt, caps) in cases.items():
        for votes in (4, 0):
            ob, arm = two_bone(faces_filter=filt, caps=caps)
            res, d = run(ob, arm, resolution=128, votes=votes)
            x, y = profile(d, d["points"])
            if name == "closed" and votes == 4:
                ref = (x, y, res["cubes"])
            rows["%s votes=%d" % (name, votes)] = {
                "cubes": res["cubes"], "cubes_vs_closed": res["cubes"] / ref[2],
                "max_ramp_difference": float(np.abs(np.interp(ref[0], x, y) - ref[1]).max()),
                "unweighted": res["points_without_weight"]}
        ob, arm = two_bone(faces_filter=filt, caps=caps)
        auto_weights([ob], arm)
        w = read_weights([ob], ["a", "b"])
        rows["%s auto" % name] = {"unweighted": int((w.sum(1) < 1e-6).sum()), "points": len(w)}
    return rows


def test_y():
    reset()
    ends = [(0, 0, -1.0), (0.8, 0, 0.7), (-0.8, 0, 0.7)]
    ob = mesh("y", *join(*[tube((0, 0, 0), e, 0.18, 20, 30) for e in ends]))
    arm = armature([("down", (0, 0, 0), ends[0]), ("right", (0, 0, 0), ends[1]), ("left", (0, 0, 0), ends[2])])
    res, d = run(ob, arm, resolution=128)
    w, p = d["weights"], d["points"]
    # Far ends must belong to their own bone only; left and right mirror each other.
    tip = [float(w[np.linalg.norm(p - np.array(e), axis=1) < 0.25, i].mean()) for i, e in enumerate(ends)]
    mirror = p * [-1, 1, 1]
    near = np.array([np.argmin(((p - q) ** 2).sum(1)) for q in mirror])
    ok = np.linalg.norm(p[near] - mirror, axis=1) < 1e-4
    asym = float(np.abs(w[ok, 1] - w[near[ok], 2]).max()) if ok.any() else None
    draw.png(os.path.join(PICS, "y_shape.png"), draw.render(p, d["tris"], draw.bone_colours(w), "front", 450))
    return {"tip_own_weight": tip, "mirror_difference_max": asym, "mirrored_points": int(ok.sum()),
            "sum_error": res["cube_sum_error_max"], "seconds": res["seconds"], "cubes": res["cubes"]}


def box(c, s):
    c = np.array(c, float)
    v = [c + np.array([(i & 1) - 0.5, ((i >> 1) & 1) - 0.5, ((i >> 2) & 1) - 0.5]) * s for i in range(8)]
    f = [[0, 2, 3, 1], [4, 5, 7, 6], [0, 1, 5, 4], [2, 6, 7, 3], [0, 4, 6, 2], [1, 3, 7, 5]]
    return v, f


def test_loose():
    out = {}
    for name in ("volume", "auto"):
        reset()
        parts = [tube((-2, 0, 0), (2, 0, 0), 0.25, 24, 40),
                 box((1.0, 0, 0.29), 0.08),        # button just off the skin
                 box((-1.0, 0, 0.6), 0.1),         # far loose piece
                 box((-1.0, 0, 0.0), 0.15),        # piece inside the body
                 box((1.0, 0, 0.0), 0.02)]         # tiny piece on the bone
        sizes = [len(p[0]) for p in parts]
        ob = mesh("loose", *join(*parts))
        arm = armature([("a", (-2, 0, 0), (0, 0, 0)), ("b", (0, 0, 0), (2, 0, 0))])
        if name == "volume":
            res, d = run(ob, arm, resolution=96)
            w = d["weights"]
            extra = {"cubes_unheated": res["cubes_unheated"], "from_nearest": res["points_from_nearest_cube"]}
        else:
            auto_weights([ob], arm)
            w = read_weights([ob], ["a", "b"])
            extra = {}
        base, row = 0, {}
        for label, n in zip(("tube", "button_near", "piece_far", "piece_inside", "tiny_on_bone"), sizes):
            part = w[base:base + n]; base += n
            row[label] = {"unweighted": int((part.sum(1) < 1e-6).sum()), "points": n,
                          "weight_b": [float(part[:, 1].min()), float(part[:, 1].max())]}
        out[name] = dict(row, **extra)
    return out


def test_dump():
    """Small grid with the matrix written out, for the direct-solve cross check outside."""
    reset()
    ends = [(0, 0, -1.0), (0.8, 0, 0.7), (-0.8, 0, 0.7)]
    ob = mesh("y", *join(*[tube((0, 0, 0), e, 0.18, 12, 10) for e in ends]))
    arm = armature([("down", (0, 0, 0), ends[0]), ("right", (0, 0, 0), ends[1]), ("left", (0, 0, 0), ends[2])])
    out = {}
    res, d = run(ob, arm, resolution=64, tol=1e-9, precond="jacobi", keep="field")
    top = d["levels"][0]
    np.savez(os.path.join(ROOT, "tmp", "system.npz"), nb=np.stack(top.nb, 1), w=np.stack([w[:, 0] for w in top.w], 1),
             diag=top.diag[:, 0], b=d["rhs"](slice(None)))
    for tol in (1e-2, 1e-3, 1e-4, 1e-5, 1e-6):
        for precond in ("multigrid", "jacobi"):
            res, d = run(ob, arm, resolution=64, tol=tol, precond=precond, keep="field")
            np.save(os.path.join(ROOT, "tmp", "x_%s_%g.npy" % (precond, tol)), d["field"][d["nodes"]])
            out["%s %g" % (precond, tol)] = {"iterations": res["iterations_max"], "sum_error": res["cube_sum_error_max"],
                                            "solve_s": res["stage_seconds"]["solve"], "unknowns": res["unknowns"]}
    return out


TESTS = dict(tube=test_tube, sharpness=test_sharpness, pair=test_pair, holes=test_holes, y=test_y,
             loose=test_loose, dump=test_dump)
for name, fn in TESTS.items():
    if not ONLY or name in ONLY:
        OUT[name] = fn()
        save_json("shapes_%s.json" % name, OUT[name])
        print("#####", name)
        print(json.dumps(OUT[name], default=float) if name != "pair" else "\n".join(
            "%s %-6s gap %.3f res %s gapcubes %.2f across %.1f final mean %.4f max %.3f >10%% %.3f" % (
                q["method"], q.get("rule", ""), q["gap"], q.get("resolution", "-"), q.get("gap_in_cubes", 0),
                q.get("cubes_across", 0), q["final"]["mean"], q["final"]["max"], q["final"]["points_over_10pc"]) for q in OUT[name]))
