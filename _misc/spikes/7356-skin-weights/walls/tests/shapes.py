# What it is: walls tests on simple shapes with a known right answer (issue #7356).
# Must never: save .blend files.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

R = 0.1
GAPS = (-0.5, 0.0, 0.5, 1.0, 2.0)     # in cubes; negative = overlapping
COARSE, FINE = 2.5, 6.0               # cubes across a tube of diameter 2R


def chain(prefix, head, tail, root="root"):
    """Two helper bones (no weights) and the bone itself, so different prefixes are far apart."""
    return [(prefix + "_h1", (0, 0, -1), (0, 0, -0.9), root, False),
            (prefix + "_h2", (0, 0, -0.9), (0, 0, -0.8), prefix + "_h1", False),
            (prefix, head, tail, prefix + "_h2", True)]


ROOTBONE = [("root", (0, 0, -1.2), (0, 0, -1), None, False)]


def cols(names, keys):
    return [i for i, n in enumerate(names) if n.startswith(keys)]


def pair(gap_cubes, across, extra, deg=0, axis=(0, 0, 1), phase=1.0):
    h = 2 * R / across * phase
    y = R + gap_cubes * h / 2
    v, f, lab = join([tube((-0.5, -y, 0), (0.5, -y, 0), R), tube((-0.5, y, 0), (0.5, y, 0), R)])
    bones = ROOTBONE + chain("a", (-0.45, -y, 0), (0.45, -y, 0)) + chain("b", (-0.45, y, 0), (0.45, y, 0))
    res, w, names, pts = run(v, f, bones, h, extra, deg, axis)
    a, b = names.index("a"), names.index("b")
    other = np.where(lab == 0, w[:, b], w[:, a])
    # Points inside the other tube have no right answer when the tubes overlap.
    keep = np.ones(len(lab), bool)
    if gap_cubes < 0:
        back = np.array(turn(pts, -deg, axis))
        keep = np.hypot(back[:, 1] - np.where(lab == 0, y, -y), back[:, 2]) > R + h
    other = other[keep]
    return {"leak": float(other.mean() * 100), "over10": float((other > 0.1).mean() * 100),
            "unweighted": res["points_without_weight"], "nearest": res["points_from_nearest_cube"]}


def test_pair():
    rows = []
    for name, extra in VARIANTS.items():
        for across in (COARSE, FINE):
            for gap in GAPS:
                # three slightly different cube sizes: the answer depends on how the grid falls
                got = [pair(gap, across, extra, phase=p) for p in (0.93, 1.0, 1.07)]
                turned = [pair(gap, across, extra, 7), pair(gap, across, extra, 30, (1, 1, 1))]
                rows.append({"variant": name, "across": across, "gap_cubes": gap,
                             "leak": float(np.mean([g["leak"] for g in got])),
                             "leak_range": [min(g["leak"] for g in got), max(g["leak"] for g in got)],
                             "leak_turn7": turned[0]["leak"], "leak_turn30": turned[1]["leak"],
                             "nearest": got[1]["nearest"]})
    return rows


FR, FLEN = 0.08, 0.7


def comb(gap_cubes, across, extra, palm_bones=True, deg=0, axis=(0, 0, 1)):
    """Five tubes in a row on a palm block; fingers along +x, side by side along y."""
    h = 2 * FR / across
    step = 2 * FR + gap_cubes * h
    ys = [(i - 2) * step for i in range(5)]
    half = 2 * step + FR
    parts = [box((-0.6, -half, -FR), (0.0, half, FR), 24)]
    parts += [tube((-0.06, y, 0), (FLEN, y, 0), FR, 16, 40) for y in ys]
    v, f, lab = join(parts)
    bones = [("hand", (-0.75, 0, 0), (-0.45, 0, 0), None, True)]
    for i, y in enumerate(ys):
        parent = "hand"
        if palm_bones:
            bones.append(("palm%d" % i, (-0.45, y * 0.4, 0), (0.0, y, 0), "hand", True))
            parent = "palm%d" % i
        bones.append(("f%da" % i, (0.0, y, 0), (0.35, y, 0), parent, True))
        bones.append(("f%db" % i, (0.35, y, 0), (FLEN - 0.02, y, 0), "f%da" % i, True))
    res, w, names, pts = run(v, f, bones, h, extra, deg, axis)
    back = np.array(turn(pts, -deg, axis))
    leak, base_own, mid_own = [], [], []
    for i in range(5):
        own = cols(names, ("f%da" % i, "f%db" % i))
        others = [j for j in cols(names, ("f",)) if j not in own]
        part = (lab == i + 1) & (back[:, 0] > 0.12)
        if gap_cubes < 0:
            part &= np.all([np.hypot(back[:, 1] - y, back[:, 2]) > FR + h for k, y in enumerate(ys) if k != i], 0)
        leak.append(w[part][:, others].sum(1))
        ring = (lab == i + 1) & (np.abs(back[:, 0] - 0.04) < 0.03)
        base_own.append(w[ring][:, own].sum(1).mean())
        ring = (lab == i + 1) & (np.abs(back[:, 0] - 0.2) < 0.03)
        mid_own.append(w[ring][:, own].sum(1).mean())
    leak = np.concatenate(leak)
    return {"leak": float(leak.mean() * 100), "over10": float((leak > 0.1).mean() * 100),
            "own_at_base": float(np.mean(base_own)), "own_at_0.2": float(np.mean(mid_own)),
            "unweighted": res["points_without_weight"]}


def test_comb():
    rows = []
    for name, extra in VARIANTS.items():
        for across in (COARSE, FINE):
            for gap in GAPS:
                r = dict(variant=name, across=across, gap_cubes=gap, **comb(gap, across, extra))
                r["leak_turn7"] = comb(gap, across, extra, deg=7)["leak"]
                r["leak_turn30"] = comb(gap, across, extra, deg=30, axis=(1, 1, 1))["leak"]
                rows.append(r)
    # threshold: hops, with and without palm bones
    for palm in (True, False):
        for hops in (1, 2, 3, 4):
            for gap in (0.0, 1.0):
                extra = dict(VARIANTS["surf+skel"], hops=hops)
                rows.append(dict(variant="hops%d" % hops, palm_bones=palm, gap_cubes=gap,
                                 **comb(gap, FINE, extra, palm)))
    return rows


def arm_on_torso(gap_cubes, across, extra, deg=0, axis=(0, 0, 1)):
    """A tube (upper and fore arm) lying along the side of a block torso."""
    h = 2 * R / across
    y = 0.3 + gap_cubes * h + R
    v, f, lab = join([box((-0.2, -0.3, -0.6), (0.2, 0.3, 0.6), 24),
                      tube((0, y, 0.55), (0, y, -0.55), R, 20, 60)])
    bones = [("spine", (0, 0, -0.55), (0, 0, 0.25), None, True),
             ("chest", (0, 0, 0.25), (0, 0, 0.55), "spine", True),
             ("shoulder", (0, 0.05, 0.5), (0, 0.22, 0.55), "chest", True),
             ("upper", (0, y, 0.52), (0, y, 0.0), "shoulder", True),
             ("fore", (0, y, 0.0), (0, y, -0.52), "upper", True)]
    res, w, names, pts = run(v, f, bones, h, extra, deg, axis)
    back = np.array(turn(pts, -deg, axis))
    torso_cols = cols(names, ("spine", "chest"))
    arm_cols = cols(names, ("upper", "fore"))
    low = back[:, 2] < 0.0            # the forearm half; the upper arm joins at the shoulder
    on_arm = w[(lab == 1) & low][:, torso_cols].sum(1)
    on_torso = w[(lab == 0) & low & (back[:, 1] > 0.25)][:, arm_cols].sum(1)
    upper = w[(lab == 1) & (back[:, 2] > 0.1) & (back[:, 2] < 0.35)][:, torso_cols].sum(1)
    return {"forearm_from_torso": float(on_arm.mean() * 100), "torso_side_from_arm": float(on_torso.mean() * 100),
            "upper_from_torso": float(upper.mean() * 100)}


def test_torso():
    rows = []
    for name, extra in VARIANTS.items():
        for across in (COARSE, FINE):
            for gap in (-0.5, 0.0, 0.5, 1.0, 2.0):
                r = dict(variant=name, across=across, gap_cubes=gap, **arm_on_torso(gap, across, extra))
                r["turn7"] = arm_on_torso(gap, across, extra, 7)["forearm_from_torso"]
                r["turn30"] = arm_on_torso(gap, across, extra, 30, (1, 1, 1))["forearm_from_torso"]
                rows.append(r)
    return rows


def cloth(gap_cubes, across, kind, extra):
    """Skin tube with two bones and a garment around it: 'sheet' one surface, 'solid' with thickness."""
    h = 2 * R / across
    r = R + gap_cubes * h
    parts = [tube((-0.5, 0, 0), (0.5, 0, 0), R), tube((-0.4, 0, 0), (0.4, 0, 0), r, 20, 32, caps=False)]
    if kind == "solid":
        # outer surface plus inner surface facing in, rims closed
        outer = tube((-0.4, 0, 0), (0.4, 0, 0), r + 0.6 * h, 20, 32, caps=False)
        inner = tube((-0.4, 0, 0), (0.4, 0, 0), r, 20, 32, caps=False, inward=True)
        v2, f2 = list(outer[0]) + list(inner[0]), list(outer[1]) + [[i + len(outer[0]) for i in q] for q in inner[1]]
        for ring, flip in ((0, False), (32, True)):
            for s in range(20):
                a, b = ring * 20 + s, ring * 20 + (s + 1) % 20
                q = [a, b, b + len(outer[0]), a + len(outer[0])]
                f2.append(q[::-1] if not flip else q)
        parts[1] = (v2, f2)
    v, f, lab = join(parts)
    bones = [("a", (-0.5, 0, 0), (0, 0, 0), None, True), ("b", (0, 0, 0), (0.5, 0, 0), "a", True)]
    res, w, names, pts = run(v, f, bones, h, extra)
    x = pts[:, 0]
    skin_x, order = np.unique(np.round(x[lab == 0], 5), return_inverse=True)
    skin_w = np.bincount(order, w[lab == 0, 1]) / np.bincount(order)
    diff = np.abs(w[lab == 1, 1] - np.interp(x[lab == 1], skin_x, skin_w))
    return {"cloth_vs_skin_mean": float(diff.mean()), "cloth_vs_skin_max": float(diff.max()),
            "unweighted": res["points_without_weight"], "nearest": res["points_from_nearest_cube"],
            "unheated": res["cubes_unheated"]}


def test_cloth():
    rows = []
    for name, extra in VARIANTS.items():
        for kind in ("sheet", "solid"):
            for gap in (0.0, 0.5, 1.0, 3.0):
                rows.append(dict(variant=name, kind=kind, gap_cubes=gap, **cloth(gap, FINE, kind, extra)))
    return rows


if __name__ == "__main__":
    which = sys.argv[sys.argv.index("--") + 1:]
    for name in which or ("pair", "comb", "torso", "cloth"):
        t = time.time()
        rows = globals()["test_" + name]()
        save_json("shapes_%s.json" % name, rows)
        print("==", name, "%.0f s" % (time.time() - t))
        for r in rows:
            print(json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()}))
