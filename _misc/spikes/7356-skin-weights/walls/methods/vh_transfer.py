# What it is: "Volume Weights" prototype, part 4: cube values to mesh points, clean-up, sharpness (issue #7356).
# Must never: derive weights or falloffs from distances through the cubes.
"""Trilinear read-back that stays on its own side of a gap: of the 8 surrounding cubes
only those linked (inside that 2x2x2 block) to the point's own cube take part, so a
future wall is respected here as well."""
import numpy as np

CORNERS = np.array([(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)])


def nearest_cubes(grid, cubes, usable, points, block=200_000):
    """Nearest usable cube of each point: look in growing boxes around it, not at every cube."""
    best = np.full(len(points), -1)
    todo = np.arange(len(points))
    cell = np.clip(np.floor((points - grid.origin) / grid.h).astype(np.int64), 0, np.array(grid.shape) - 1)
    radius = 1
    while len(todo):
        axis = np.arange(-radius, radius + 1)
        offs = np.stack(np.meshgrid(axis, axis, axis, indexing="ij"), -1).reshape(-1, 3)
        whole = radius >= max(grid.shape)
        step = max(1, block // len(offs))
        left = []
        for s in range(0, len(todo), step):
            sel = todo[s:s + step]
            q = np.clip(cell[sel][:, None] + offs[None], 0, np.array(grid.shape) - 1)
            node = cubes.index[q[..., 0], q[..., 1], q[..., 2]]
            d = ((grid.centre(q) - points[sel][:, None]) ** 2).sum(2)
            d[~usable[node]] = np.inf
            pick = d.argmin(1)
            row = np.arange(len(sel))
            sure = (d[row, pick] <= ((radius - 0.5) * grid.h) ** 2) | (whole & np.isfinite(d[row, pick]))
            best[sel[sure]] = node[row[sure], pick[sure]]
            left.append(sel[~sure])
        todo = np.concatenate(left)
        if radius > 24 and len(todo):       # far from the body (loose parts): search every cube once
            nodes = np.flatnonzero(usable[:-1])
            centres = grid.centre(cubes.ijk[nodes])
            for i in todo:
                best[i] = nodes[((centres - points[i]) ** 2).sum(1).argmin()]
            break
        radius *= 2
    return best


class Stencil:
    """Which cubes each point reads, and how much. Built once, applied to any batch of bones,
    so the values of all bones never have to be in memory at the same time."""

    def __init__(self, grid, cubes, heated, points, normals=None):
        self.node, self.tw, full = self._read(grid, cubes, heated, points, normals, 0.0)
        # Heat cannot leave through the skin, so just below a skin point it is the same as on it. Reading
        # a little deeper finds all 8 cubes; with some missing the reading is shifted sideways by up to
        # half a cube, which shows as blotches. Only taken when it really finds more.
        for depth in (0.5, 1.0, 1.5) if normals is not None else ():
            node, tw, total = self._read(grid, cubes, heated, points, normals, depth)
            better = total > full + 0.02
            self.node[better], self.tw[better], full[better] = node[better], tw[better], total[better]
        good = full > 1e-9
        usable = np.append(heated, False)
        lost = np.flatnonzero(~good)
        self.lost = len(lost)
        if len(lost):                       # nothing usable around the point: take the nearest heated cube
            self.node[lost, 0], self.tw[lost, 0] = nearest_cubes(grid, cubes, usable, points[lost]), 1

    @staticmethod
    def _read(grid, cubes, heated, points, normals, depth):
        rel = (points - grid.origin) / grid.h - depth * (normals if normals is not None else 0)
        own = np.clip(np.floor(rel).astype(np.int64), 0, np.array(grid.shape) - 1)
        base = np.clip(np.floor(rel - 0.5).astype(np.int64), 0, np.array(grid.shape) - 2)
        frac = np.clip(rel - 0.5 - base, 0, 1)
        usable = np.append(heated, False)
        node = np.stack([cubes.index[tuple((base + c).T)] for c in CORNERS], 1)
        ok = usable[node]
        anchor = np.clip(own - base, 0, 1)
        start = anchor[:, 0] * 4 + anchor[:, 1] * 2 + anchor[:, 2]
        reach = np.zeros_like(ok)
        # A point whose own cube is not solid ("centre" rule) starts from its closest solid corner.
        close = np.stack([np.prod(np.where(c, frac, 1 - frac), 1) for c in CORNERS], 1) + 1e-9
        start = np.where(ok[np.arange(len(points)), start], start, np.where(ok, close, 0).argmax(1))
        reach[np.arange(len(points)), start] = True
        reach &= ok
        linked = {}
        for c, off in enumerate(CORNERS):
            for axis, bit in enumerate((4, 2, 1)):
                if not off[axis]:
                    a = node[:, c]
                    w = np.where(a < cubes.n, cubes.w[np.minimum(a, cubes.n - 1), axis * 2], 0)
                    linked[c, c + bit] = w > 0
        for _ in range(4):
            for (c, d), link in linked.items():
                reach[:, d] |= reach[:, c] & link & ok[:, d]
                reach[:, c] |= reach[:, d] & link & ok[:, c]
        tw = np.stack([np.prod(np.where(c, frac, 1 - frac), 1) for c in CORNERS], 1) * reach
        total = tw.sum(1)
        good = total > 1e-9
        tw = np.where(good[:, None], tw / np.maximum(total, 1e-20)[:, None], 0).astype(np.float32)
        return np.where(reach, node, cubes.n), tw, total

    def apply(self, field):
        padded = np.concatenate([field, np.zeros((1, field.shape[1]), field.dtype)])
        out = np.zeros((len(self.node), field.shape[1]), np.float32)
        for c in range(8):
            out += self.tw[:, c:c + 1] * np.take(padded, self.node[:, c], axis=0)
        return out


def clean(raw, sharpness=1.0, limit=4, drop=0.005):
    """Sharpness (w ** p), keep the strongest `limit` bones, drop tiny ones, sum to 1."""
    w = np.clip(raw.astype(np.float64), 0, 1)
    w /= np.maximum(w.sum(1, keepdims=True), 1e-20)
    w[w < drop] = 0
    if sharpness != 1.0:
        w = (w / np.maximum(w.max(1, keepdims=True), 1e-20)) ** sharpness
    if limit and limit < w.shape[1]:
        # Everything not clearly above the first bone over the limit goes, ties included: keeping
        # one of two equal weights (left and right on the middle plane) would break symmetry.
        first_out = -np.sort(-w, axis=1)[:, limit:limit + 1]
        w[(w <= first_out + 1e-3) & (first_out > 0) & (w < w.max(1, keepdims=True))] = 0
    w /= np.maximum(w.sum(1, keepdims=True), 1e-20)
    w[w < drop] = 0
    w /= np.maximum(w.sum(1, keepdims=True), 1e-20)
    return w
