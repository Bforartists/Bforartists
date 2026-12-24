# What it is: "Volume Weights" prototype, part 1: fill the body with cubes (issue #7356).
# Must never: derive weights or falloffs from distances through the cubes, or change any Blender data.
"""Inside / surface / outside on a uniform grid.

A cube is solid when any of three tests says so:
  1. it touches a triangle (the shell; keeps thin and open parts),
  2. a flood from the grid border cannot reach it (closed meshes, whatever the normals do),
  3. at least `votes` of the six axis rays from its centre see a non-zero winding
     (meshes with holes: a ray through the hole misses, the other five do not).
Test 3 needs consistently oriented faces, but unlike a morphological closing pass it
never joins two closed parts that are merely near each other.
"""
import numpy as np

CHUNK = 200_000


class Grid:
    def __init__(self, lo, hi, h, pad=2):
        self.h = float(h)
        # Centred on the mesh with an odd cube count: a symmetric character gets a symmetric
        # grid, and bones on its middle plane run through cube centres, not along a face.
        self.shape = tuple((int(np.ceil((b - a) / self.h)) + 2 * pad) | 1 for a, b in zip(lo, hi))
        self.origin = (np.asarray(lo, np.float64) + hi) / 2 - np.array(self.shape) * self.h / 2

    @property
    def size(self):
        return int(np.prod(self.shape))

    def centre(self, ijk):
        return self.origin + (np.asarray(ijk) + 0.5) * self.h


def split_large(tri, limit):
    """Cut triangles in four until every edge is at most `limit`; same surface, small boxes."""
    done = []
    while len(tri):
        e = np.stack([tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 1], tri[:, 0] - tri[:, 2]], 1)
        big = (e * e).sum(2).max(1) > limit * limit
        done.append(tri[~big])
        t = tri[big]
        if not len(t):
            break
        a, b, c = t[:, 0], t[:, 1], t[:, 2]
        ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
        tri = np.concatenate([np.stack(q, 1) for q in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))])
    return np.concatenate(done)


def _ranges(lo, n):
    """All integer points of many small boxes. Returns (box index, points)."""
    count = n.prod(1)
    idx = np.repeat(np.arange(len(n)), count)
    off = np.arange(count.sum()) - np.repeat(np.cumsum(count) - count, count)
    pts = np.empty((len(idx), n.shape[1]), np.int64)
    for axis in range(n.shape[1] - 1, -1, -1):
        m = n[idx, axis]
        pts[:, axis] = lo[idx, axis] + off % m
        off //= m
    return idx, pts


def surface_cubes(grid, tri):
    """Exact triangle / cube overlap (separating axes), so the shell has no 6-connected leaks."""
    g = (tri - grid.origin) / grid.h
    g = split_large(g, 2.0)
    out = np.zeros(grid.shape, bool)
    lo = np.floor(g.min(1) - 1e-6).astype(np.int64)
    hi = np.floor(g.max(1) + 1e-6).astype(np.int64)
    lo = np.maximum(lo, 0)
    hi = np.minimum(hi, np.array(grid.shape) - 1)
    for s in range(0, len(g), CHUNK // 16):
        t = g[s:s + CHUNK // 16]
        l, n = lo[s:s + len(t)], hi[s:s + len(t)] - lo[s:s + len(t)] + 1
        idx, cube = _ranges(l, n)
        v = t[idx] - (cube + 0.5)[:, None, :]           # triangle relative to the cube centre
        edges = np.stack([v[:, 1] - v[:, 0], v[:, 2] - v[:, 1], v[:, 0] - v[:, 2]], 1)
        normal = np.cross(edges[:, 0], edges[:, 1])
        half = 0.5 + 1e-6
        hit = np.abs((normal * v[:, 0]).sum(1)) <= half * np.abs(normal).sum(1)
        for e in range(3):
            for axis in range(3):
                a = np.zeros((len(idx), 3))
                j, k = (axis + 1) % 3, (axis + 2) % 3
                a[:, j], a[:, k] = -edges[:, e, k], edges[:, e, j]
                p = (v * a[:, None, :]).sum(2)
                r = half * np.abs(a).sum(1)
                hit &= (p.min(1) <= r) & (p.max(1) >= -r)
        out[tuple(cube[hit].T)] = True
    return out


def winding_votes(grid, tri):
    """For each cube centre, how many of the six axis rays see a non-zero winding number."""
    g = (tri - grid.origin) / grid.h
    votes = np.zeros(grid.shape, np.int8)
    for axis in range(3):
        u, v = (axis + 1) % 3, (axis + 2) % 3
        nu, nv, na = grid.shape[u], grid.shape[v], grid.shape[axis]
        # Jitter: rays exactly on a mesh edge (symmetric meshes) would be counted twice.
        p = g[:, :, [u, v]] - np.array([0.5 + 1.37e-4, 0.5 + 2.91e-4])
        lo = np.maximum(np.ceil(p.min(1)).astype(np.int64), 0)
        hi = np.minimum(np.floor(p.max(1)).astype(np.int64), [nu - 1, nv - 1])
        n = np.maximum(hi - lo + 1, 0)
        keep = np.flatnonzero(n.prod(1) > 0)
        cross = np.zeros(nu * nv * (na + 1), np.int32)
        for s in range(0, len(keep), 2000):
            k = keep[s:s + 2000]
            idx, col = _ranges(lo[k], n[k])
            t = k[idx]
            a, b, c = p[t, 0], p[t, 1], p[t, 2]
            def side(x, y):
                return (y[:, 0] - x[:, 0]) * (col[:, 1] - x[:, 1]) - (y[:, 1] - x[:, 1]) * (col[:, 0] - x[:, 0])
            w0, w1, w2 = side(b, c), side(c, a), side(a, b)
            area = w0 + w1 + w2
            inside = (((w0 > 0) & (w1 > 0) & (w2 > 0)) | ((w0 < 0) & (w1 < 0) & (w2 < 0)))
            t, col, w0, w1, w2, area = t[inside], col[inside], w0[inside], w1[inside], w2[inside], area[inside]
            depth = (w0 * g[t, 0, axis] + w1 * g[t, 1, axis] + w2 * g[t, 2, axis]) / area
            first = np.clip(np.ceil(depth - 0.5).astype(np.int64), 0, na)   # first centre above the hit
            np.add.at(cross, (col[:, 0] * nv + col[:, 1]) * (na + 1) + first, np.sign(area).astype(np.int32))
        cross = cross.reshape(nu, nv, na + 1)
        below = np.cumsum(cross, axis=2)
        total = below[:, :, -1:]
        for wind in (below[:, :, :na], total - below[:, :, :na]):
            votes += np.transpose(wind != 0, np.argsort([u, v, axis])).astype(np.int8)
    return votes


def flood_outside(blocked):
    """Plain 6-connected flood from the border, run as sweeps along the axes."""
    free = ~blocked
    out = np.zeros_like(free)
    for axis in range(3):
        for end in (0, -1):
            s = [slice(None)] * 3
            s[axis] = end
            out[tuple(s)] = free[tuple(s)]
    count = -1
    while True:
        for axis in range(3):
            f, o = np.moveaxis(free, axis, 0), np.moveaxis(out, axis, 0)
            for i in range(1, len(f)):
                o[i] |= o[i - 1] & f[i]
            for i in range(len(f) - 2, -1, -1):
                o[i] |= o[i + 1] & f[i]
        new = int(out.sum())
        if new == count:
            return out
        count = new


def grow(mask):
    """The mask and all 26 neighbours of its cubes (the grid has an empty border, so wrapping is harmless)."""
    for axis in range(3):
        mask = mask | np.roll(mask, 1, axis) | np.roll(mask, -1, axis)
    return mask


def fill(grid, tri, votes=4, solid_rule="touch"):
    """Returns (solid, surface, info)."""
    surface = surface_cubes(grid, tri)
    reached = flood_outside(surface)
    flood_inside = ~reached & ~surface
    ray_inside = np.zeros_like(surface)
    if votes:
        ray_inside = winding_votes(grid, tri) >= votes
    inside = flood_inside | ray_inside
    if solid_rule == "centre":
        # Variant for tests: shell cubes count only where no solid cube is around them (thin parts).
        # All 26 neighbours are asked: with 6, crumbs stay on every slanted skin, and two crumbs
        # facing each other link two fingers.
        thin = surface & ~grow(inside)
        # The shell cube between a thin part and the body must stay, or a wing or ear of a single
        # sheet is cut off from the body and gets a hard seam.
        solid = inside | thin | (surface & grow(thin))
    else:
        solid = inside | surface
    info = {"cubes_surface": int(surface.sum()), "cubes_solid": int(solid.sum()),
            "inside_by_flood": int(flood_inside.sum()),
            "inside_only_by_rays": int((ray_inside & ~flood_inside & ~surface).sum())}
    return solid, surface, info


def thickness(points, normals, polys_tree, limit):
    """Ray from each point inwards to the opposite skin; only used to choose the cube size."""
    out = []
    for p, n in zip(points, normals):
        hit = polys_tree.ray_cast(p - n * limit * 1e-4, -n)
        if hit[0] is not None:
            out.append(hit[3])
    return np.array(out)
