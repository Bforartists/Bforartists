# What it is: choose core and tie on characters (issue #7356): joints, leaks, and how much the weights change
#   when the character is turned 7 degrees or the grid moves half a cube.
# Must never: save .blend files.
# usage: tune.py <case> <core/tie> ...
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from realcommon import *

ARGS = sys.argv[sys.argv.index("--") + 1:]


def turn(deg, axis=(0.3, 0.2, 0.93)):
    return PS.rotation(axis, deg, (0, 0, 0))[:3, :3]


def weights(c, turned=None, **opt):
    arm, meshes = c.build(turn=turned)
    s = ring_heat.Session(meshes, arm, dict(ring=False, **opt))
    return s, c.ordered(s, s.weights())


def main():
    c = Case(ARGS[0])
    out = {}
    arm, meshes = c.build()
    auto_weights(meshes, arm)
    out["today"] = c.measure(normalised(read_weights(meshes, c.names)))
    print("today", json.dumps(out["today"]), flush=True)
    for pair in ARGS[1:]:
        core, tie = [float(x) for x in pair.split("/")]
        opt = dict(core=core, tie=tie)
        if core == 0:                       # the old one-cube wire, approximated by a tiny core
            opt = dict(core=0.02, tie=tie)
        s, w = weights(c, **opt)
        row = c.measure(w)
        for label, more in (("turned7", dict(turned=turn(7.0))), ("grid_half_cube", dict(grid_shift=0.5))):
            _, other = weights(c, **opt, **more, resolution=int(round(float(np.ptp(c.co, axis=0).max()) / s.h)))
            d = np.abs(other - w).sum(1) / 2
            row[label] = dict(points_over_10pc=float((d > 0.1).mean() * 100), mean=float(d.mean() * 100))
        row["cube_mm"] = s.h * 1000
        out[pair] = row
        print(pair, json.dumps(row), flush=True)
    save_json("tune_%s.json" % ARGS[0], out)


main()
