"""How much surface of one part lies close to another in the touching cases (issue #7356, bench version 2). Run: sh ../run.sh <full path>/touch_check.py. Writes nothing."""
import os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from mathutils.bvhtree import BVHTree
from benchlib import cases as C
rng = np.random.default_rng(0)


def tris(p, ks):
    return np.array([(f[0], f[i], f[i + 1]) for f in p.faces if all(p.home[q] in ks for q in f) for i in range(1, len(f) - 1)])


F = [(["index.L"], ["middle.L"]), (["ring.L"], ["middle.L"]), (["pinky.L"], ["ring.L"])]
L = [(["leg.L"], ["leg.R"])]
A = [(["arm.L"], ["torso"]), (["hand.L"], ["leg.L", "torso"])]
for c, pairs in (("biped_light_legs_together", L), ("female_legs_touch", L), ("biped_light_arm_on_torso", A),
                 ("heavy_arm_touch", A), ("hand_closed", F), ("hand_realistic", F)):
    case = C.load(c)
    p, n = case["pieces"][0], case["part_names"]
    print("TOUCH", c, {k: v for k, v in case["extra"].items() if k != "placed_by_mm"})
    for x, y in pairs:
        t = tris(p, [n.index(v) for v in x])
        q = p.co[t]
        area = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1)
        pick = q[rng.choice(len(q), 20000, p=area / area.sum())]
        a, b = rng.random((2, 20000))
        flip = a + b > 1
        a[flip], b[flip] = 1 - a[flip], 1 - b[flip]
        s = pick[:, 0] + a[:, None] * (pick[:, 1] - pick[:, 0]) + b[:, None] * (pick[:, 2] - pick[:, 0])
        tree = BVHTree.FromPolygons(p.co.tolist(), tris(p, [n.index(v) for v in y]).tolist())
        d = 1000 * np.array([tree.find_nearest(v)[3] for v in s.tolist()])
        print("TOUCH %-26s %s to %s: nearer than 2 mm %.1f %%, 5 mm %.1f %%, 10 mm %.1f %%" %
              (c, x[0], "+".join(y), 100 * (d < 2).mean(), 100 * (d < 5).mean(), 100 * (d < 10).mean()), flush=True)
