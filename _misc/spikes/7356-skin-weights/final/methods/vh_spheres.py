# What it is: "Volume Weights" walls, part 2: spheres along the bones and walls from the skeleton (issue #7356).
# Must never: derive weights, falloffs or wall positions from distances through the cubes, or change Blender data.
"""Spheres give each bone the local thickness of its part; the skeleton says who may touch whom.

The radius at a point of a bone is the straight line distance to the nearest surface, so the
sphere is the largest one centred there that stays inside. A cube belongs to the bone whose
spheres it lies deepest in (distance to the bone divided by the radius there). A link between
cubes of two bones that are far apart in the skeleton is an accidental contact and is cut.
"""
import numpy as np

SAMPLES = 9
CHUNK = 200_000


def radii(tree, segments, smallest, samples=SAMPLES):
    """bones x samples: radius of the sphere at evenly spaced points of each bone."""
    from mathutils import Vector
    out = np.zeros((len(segments), samples))
    for b, (head, tail) in enumerate(segments):
        for i, t in enumerate(np.linspace(0.05, 0.95, samples)):
            d = tree.find_nearest(Vector(head + (tail - head) * t))[3]
            out[b, i] = max(d if d is not None else smallest, smallest)
    return out


def skeleton_hops(bones_all, names):
    """bones x bones: number of parent/child steps between two deform bones (999 = not joined)."""
    parent = {b.name: (b.parent.name if b.parent else None) for b in bones_all}
    chains = []
    for n in names:
        c = [n]
        while parent[c[-1]] is not None:
            c.append(parent[c[-1]])
        chains.append({x: i for i, x in enumerate(c)})
    hops = np.full((len(names), len(names)), 999)
    for i, a in enumerate(chains):
        for j, b in enumerate(chains):
            common = [a[x] + b[x] for x in a if x in b]
            if common:
                hops[i, j] = min(common)
    return hops


def owners(points, segments, rad):
    """For every cube: the bone it lies deepest in, and that depth (below 1 = inside a sphere)."""
    best = np.full(len(points), np.inf)
    who = np.zeros(len(points), np.int64)
    ts = np.linspace(0.05, 0.95, rad.shape[1])
    for s in range(0, len(points), CHUNK):
        p = points[s:s + CHUNK]
        for b, (head, tail) in enumerate(segments):
            d = tail - head
            t = np.clip((p - head) @ d / max(d @ d, 1e-20), 0, 1)
            q = p - head - t[:, None] * d
            score = np.sqrt((q * q).sum(1)) / np.interp(t, ts, rad[b])
            better = score < best[s:s + len(p)]
            best[s:s + len(p)][better] = score[better]
            who[s:s + len(p)][better] = b
    return who, best


def skeleton_walls(cubes, who, depth, hops, max_hops=2, reach=np.inf, strength=0.0):
    """Cut (or weaken) links between cubes of two bones more than max_hops apart.
    reach: only where both cubes lie within that many radii of their bone."""
    near = depth <= reach
    hit = 0
    for d in range(6):
        a = np.flatnonzero(cubes.nb[:, d] < cubes.n)
        b = cubes.nb[a, d]
        far = (hops[who[a], who[b]] > max_hops) & near[a] & near[b]
        cubes.w[a[far], d] *= strength
        hit += int(far.sum())
    return hit // 2
