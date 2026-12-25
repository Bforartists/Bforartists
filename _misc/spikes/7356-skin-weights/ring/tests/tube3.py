# What it is: what the wire core could not do (issue #7356): joint position against the cube grid, short bones,
#   the grid moved half a cube, at three ring sizes.
# Must never: save .blend files.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tube2.py")).read().split("\ndef main():")[0])
OUT = {}


def run(joint=0.0, child=None, f=1.0, res=64, **opt):
    ob, arm = build(joint=joint, child=child, rings=320)
    s, w, x, y = got(ob, arm, res, ring_scale=f, **opt)
    return s, w, x, y


s, *_ = run()
h = s.h
for f in (0.25, 1.0, 2.0):
    rows = {}
    for off in (0.0, 0.16, 0.25, 0.4, 0.5):
        s, w, x, y = run(joint=off * h, f=f)
        rows[off] = round((mid(x, y) - off * h) / h, 3)         # error of the blend centre, in cubes
    OUT["joint_error_cubes_ring%g" % f] = rows
    print("ring", f, "joint offset -> centre error in cubes", rows, flush=True)
    s0, w0, x0, y0 = run(f=f)
    s1, w1, x1, y1 = run(f=f, grid_shift=0.5)
    d = np.abs(w1 - w0).sum(1) / 2
    OUT["grid_half_cube_ring%g" % f] = dict(max=float(d.max()), over_10pc=float((d > 0.1).mean() * 100))
    print("half cube", OUT["grid_half_cube_ring%g" % f])
for f in (0.25, 1.0, 2.0):
    rows = {}
    for length in (4, 2, 1, 0.4):                                # child length in radii
        s, w, x, y = run(child=length * R, f=f, res=128)
        b = s.names.index("b")
        rows[length] = round(float(s.weights()[np.argmin(np.abs(s.points[:, 0] - (s.points[:, 0].max()))), b]), 3)
        end = np.abs(s.points[:, 0] + (s.points[:, 0].min() + 2.0) - length * R) < h
        rows[length] = round(float(s.weights()[end, b].mean()), 3)
    OUT["short_bone_own_weight_ring%g" % f] = rows
    print("short child, ring", f, "weight of the child at its own end", rows)
save_json("tube3.json", OUT)
