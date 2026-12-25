# What it is: why does an arm exactly touching a flat torso face still leak at one cube size (issue #7356).
# Must never: save .blend files.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import shapes

keep = {}
orig = volume_heat.compute_weights


def spy(ob, arm, opt):
    res = orig(ob, arm, opt)
    keep.update(res)
    return res


volume_heat.compute_weights = spy
for name in ("core+surf",):
    print(shapes.arm_on_torso(0.0, 6.0, VARIANTS[name]))
    d = keep["_data"]
    c, grid = d["cubes"], d["grid"]
    centre = grid.centre(c.ijk)
    # the bbox centre was taken out inside the method: put the contact plane where the mesh has it
    pts = d["points"]
    shift = (pts.max(0) + pts.min(0)) / 2
    y = centre[:, 1] + shift[1]
    live = c.w > 0
    for a in np.flatnonzero((y <= 0.3 + grid.h / 2) & (live.any(1)))[::1]:
        for dd in range(6):
            b = c.nb[a, dd]
            if b < c.n and live[a, dd] and y[a] <= 0.3 + 1e-3 < y[b]:
                keep.setdefault("cross", []).append((centre[a] + shift, centre[b] + shift))
    cr = keep.get("cross", [])
    print("links crossing the contact plane:", len(cr), keep["walls"])
    for a, b in cr[:: max(1, len(cr) // 12)]:
        print(np.round(a, 4), np.round(b, 4))
