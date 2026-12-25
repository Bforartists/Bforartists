# What it is: every separation result at several grid offsets and two turns; reports the worst (issue #7356).
# Must never: save .blend files.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from shapes import *
from shapes import R

OFFSETS = [(0, 0, 0)] + [tuple(v if i == a else 0 for i in range(3)) for v in (0.25, 0.5) for a in range(3)] + \
    [(0.25, 0.25, 0.25), (0.5, 0.5, 0.5)]
TURNS = [(7, (0, 0, 1)), (30, (1, 1, 1))]


def over(fn, extra, key):
    """fn(options, turn, axis) at all offsets and turns -> (worst, mean, worst of the turns)."""
    got = [fn(dict(extra, grid_offset=o), 0, (0, 0, 1))[key] for o in OFFSETS]
    turned = [fn(extra, d, a)[key] for d, a in TURNS]
    return {"worst": max(got + turned), "mean": float(np.mean(got + turned)), "worst_offset": max(got),
            "worst_turn": max(turned)}


def webbed(extra, deg, axis, gap=1.0):
    """Two tubes joined by a thin plate over one half: a web. The free half must stay apart."""
    h = 2 * R / 6
    y = R + gap * h / 2
    v, f, lab = join([tube((-0.5, -y, 0), (0.5, -y, 0), R), tube((-0.5, y, 0), (0.5, y, 0), R),
                      box((-0.5, -y, -0.01), (0.0, y, 0.01), 8)])
    bones = ROOTBONE + chain("a", (-0.45, -y, 0), (0.45, -y, 0)) + chain("b", (-0.45, y, 0), (0.45, y, 0))
    res, w, names, pts = run(v, f, bones, h, extra, deg, axis)
    back = np.array(turn(pts, -deg, axis))
    other = np.where(lab == 0, w[:, names.index("b")], w[:, names.index("a")])
    free = (lab < 2) & (back[:, 0] > 0.15)
    return {"leak": float(other[free].mean() * 100)}


def sleeved(extra, deg, axis, gap=0.5):
    """Two tubes each in its own closed sleeve (cloth layer), the sleeves a small gap apart."""
    h = 2 * R / 6
    r2 = R + h
    y = r2 + gap * h / 2
    parts = []
    for s in (-1, 1):
        parts += [tube((-0.5, s * y, 0), (0.5, s * y, 0), R), tube((-0.4, s * y, 0), (0.4, s * y, 0), r2, 20, 32, False)]
    v, f, lab = join(parts)
    bones = ROOTBONE + chain("a", (-0.45, -y, 0), (0.45, -y, 0)) + chain("b", (-0.45, y, 0), (0.45, y, 0))
    res, w, names, pts = run(v, f, bones, h, extra, deg, axis)
    other = np.where(lab < 2, w[:, names.index("b")], w[:, names.index("a")])
    return {"leak": float(other.mean() * 100)}


def main(which):
    from robust_cases import flipped
    rows = []
    for name, extra in VARIANTS.items():
        if which == "pair":
            for across in (COARSE, FINE):
                for gap in (-0.5, 0.0, 0.5, 1.0):
                    rows.append(dict(variant=name, across=across, gap_cubes=gap,
                                     **over(lambda o, d, a: pair(gap, across, o, d, a), extra, "leak")))
        elif which == "comb":
            for across in (COARSE, FINE):
                for gap in (0.0, 0.5, 1.0):
                    got = []
                    r = over(lambda o, d, a: got.append(comb(gap, across, o, True, d, a)) or got[-1], extra, "leak")
                    r["base_min"] = min(g["own_at_base"] for g in got)
                    r["base_max"] = max(g["own_at_base"] for g in got)
                    rows.append(dict(variant=name, across=across, gap_cubes=gap, **r))
        elif which == "torso":
            for across in (COARSE, FINE):
                for gap in (0.0, 0.5, 1.0):
                    got = []
                    r = over(lambda o, d, a: got.append(arm_on_torso(gap, across, o, d, a)) or got[-1], extra,
                             "forearm_from_torso")
                    r["torso_side_worst"] = max(g["torso_side_from_arm"] for g in got[:len(OFFSETS)])
                    rows.append(dict(variant=name, across=across, gap_cubes=gap, **r))
        else:
            for case, fn in (("flipped all", lambda o, d, a: flipped("all", o, d, a)),
                             ("flipped half", lambda o, d, a: flipped("half", o, d, a)),
                             ("webbed", webbed), ("sleeved", sleeved)):
                rows.append(dict(variant=name, case=case, **over(fn, extra, "leak")))
        save_json("robust_%s.json" % which, rows)
        print(name, "done", flush=True)


main(sys.argv[sys.argv.index("--") + 1])
