# What it is: "Volume Weights" review experiment: bone cores of real thickness instead of one-cube wires (issue #7356).
# Must never: derive weights or falloffs from distances through the cubes, or change any Blender data.
"""A wire one cube thick has almost no pull, and what it has depends on the cube size. Here a bone is a
round core, `core` times the local thickness, whose cubes are tied to the bone's value. The tie is
one more link of the heat balance (cube to bone), so the sum stays 1 and values stay in 0..1.
Distances used here are straight lines from the bone, never distances through the cubes."""
import numpy as np
from mathutils import Vector


def local_radius(tree, segments, samples=7, rays=12):
    """Distance bone to skin at points along each bone, from straight rays across it. The lower quarter is
    used: in a flat part (palm) the thickness counts, not the width. None = the rays found no skin."""
    out = []
    ts = np.linspace(0.08, 0.92, samples)
    for head, tail in segments:
        d = (tail - head) / max(np.linalg.norm(tail - head), 1e-12)
        u = np.cross(d, [1, 0, 0] if abs(d[0]) < 0.8 else [0, 1, 0])
        u /= np.linalg.norm(u)
        v = np.cross(d, u)
        r = np.full(samples, np.nan)
        for i, t in enumerate(ts):
            p = Vector(head + (tail - head) * t)
            hits = [tree.ray_cast(p, Vector(np.cos(a) * u + np.sin(a) * v))[3]
                    for a in np.arange(rays) * 2 * np.pi / rays]
            hits = [x for x in hits if x is not None]
            if len(hits) > rays // 2:
                r[i] = np.percentile(hits, 25)
        ok = ~np.isnan(r)
        out.append(np.interp(ts, ts[ok], r[ok]) if ok.any() else None)
    return ts, out


def ties(grid, cubes, segments, radii, core, strength):
    """Per bone (cube numbers, tie strength). Coverage is graded over one cube at the edge of the core,
    so moving or turning the grid a little changes the result only a little."""
    ts, rad = radii
    h, out = grid.h, []
    for (head, tail), r in zip(segments, rad):
        r = np.full(len(ts), h) if r is None else np.maximum(r, 0.5 * h)
        length = np.linalg.norm(tail - head)
        reach = core * r.max() + 2 * h
        lo = np.clip(np.floor((np.minimum(head, tail) - reach - grid.origin) / h).astype(int), 0, grid.shape)
        hi = np.clip(np.ceil((np.maximum(head, tail) + reach - grid.origin) / h).astype(int), 0, grid.shape)
        box = cubes.index[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]]
        at = np.argwhere(box < cubes.n)
        node = box[tuple(at.T)]
        rel = grid.centre(at + lo) - head
        d = (tail - head) / max(length, 1e-12)
        along = rel @ d
        across = np.linalg.norm(rel - along[:, None] * d, axis=1)
        local = np.interp(along / max(length, 1e-12), ts, r)
        cover = np.clip((core * local - across) / h + 0.5, 0, 1)
        # flat ends, graded too: the joint then sits where the bones meet, not on the next cube face
        cover = cover * np.clip(np.minimum(along, length - along) / h + 0.5, 0, 1)
        k = cover > 0
        out.append((node[k], (cover * strength * (h / local) ** 2)[k].astype(np.float32)))
    return out
