# What it is: "Volume Weights" prototype, part 7: the clothes option (issue #7356): copy the skin's weights.
# Must never: change mesh geometry, or weight the skin differently because clothing exists.
"""Each cloth point takes the weights of the skin point below it (along its inward normal; the nearest
skin point when that ray misses or runs far past it), then one smoothing pass over the cloth."""
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

import volume_heat
from vh_marks import PROTECT, marked_points as marked

UNIT = [Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))]


def copy_from_skin(cloth, skin, arm_obj, names, skin_weights, read, smooth=1):
    points, _, tris, _ = volume_heat.collect(skin)
    tree = BVHTree.FromPolygons(points.tolist(), tris.tolist())
    slack = 0.005 * float(np.ptp(points, axis=0).max())      # a share of the character, not metres
    for ob in cloth:
        p, n, _, _ = volume_heat.collect([ob])
        w = np.zeros((len(p), len(names)))
        for i, (co, normal) in enumerate(zip(p, n)):
            co = Vector(co)
            near = tree.find_nearest(co)
            hit = tree.ray_cast(co, -Vector(normal))
            # The ray is right for loose cloth over a curve; a miss or a hit on the far side is not.
            if hit[0] is None or hit[3] > 2.0 * near[3] + slack:
                hit = near
            corners = tris[hit[2]]
            bary = barycentric_transform(hit[0], *[Vector(points[c]) for c in corners], *UNIT)
            bary = np.clip(np.array(bary), 0, 1)
            w[i] = (bary / bary.sum()) @ skin_weights[corners]
        edges = np.array([e.vertices[:] for e in ob.data.edges], np.int64).reshape(-1, 2)
        for _ in range(smooth):
            total, count = np.zeros_like(w), np.zeros(len(w))
            for a, b in ((edges[:, 0], edges[:, 1]), (edges[:, 1], edges[:, 0])):
                np.add.at(total, a, w[b])
                np.add.at(count, a, 1)
            has = count > 0
            w[has] = 0.5 * w[has] + 0.5 * total[has] / count[has, None]
        w /= np.maximum(w.sum(1, keepdims=True), 1e-20)
        w[w < 0.005] = 0
        w /= np.maximum(w.sum(1, keepdims=True), 1e-20)
        # Protect counts on clothes too.
        old = read([ob], names)
        keep = marked([ob], PROTECT) & (old.sum(1) > 1e-4)
        w[keep] = old[keep]
        volume_heat.write([ob], [len(p)], arm_obj, [arm_obj.data.bones[x] for x in names], w)
