# What it is: "Volume Weights" prototype, part 2: cubes as a graph of links, and the bone sources (issue #7356).
# Must never: derive weights or falloffs from distances through the cubes, or change any Blender data.
"""The solve sees only nodes, links and fixed values.

Later steps plug in here: a wall is a link weight set to 0, the joint ring is a smaller
set of fixed source cubes near a joint. Neither needs another change.
"""
import numpy as np


class Cubes:
    """Solid cubes as nodes. `nb[n, d]` is the neighbour in direction d (or n = none), `w` the link weight."""

    def __init__(self, solid):
        self.ijk = np.argwhere(solid)
        self.n = len(self.ijk)
        self.index = np.full(solid.shape, self.n, np.int64)   # self.n means "not solid"
        self.index[solid] = np.arange(self.n)
        self.nb = np.full((self.n, 6), self.n, np.int64)
        for d in range(6):
            q = self.ijk.copy()
            q[:, d // 2] += 1 if d % 2 == 0 else -1
            ok = (q[:, d // 2] >= 0) & (q[:, d // 2] < solid.shape[d // 2])
            self.nb[ok, d] = self.index[tuple(q[ok].T)]
        self.w = (self.nb < self.n).astype(np.float32)

    def heated(self, sources):
        """Plain connectivity flood: which cubes have a link path to any source cube."""
        seen = np.zeros(self.n + 1, bool)
        seen[sources] = True
        front = np.asarray(sources)
        while len(front):
            nxt = np.where(self.w[front] > 0, self.nb[front], self.n).ravel()
            nxt = nxt[~seen[nxt] & (nxt < self.n)]
            front = np.unique(nxt)
            seen[front] = True
        return seen[:self.n]


def bone_sources(grid, cubes, segments):
    """Cubes each bone passes through. Returns (list of node arrays, report)."""
    centres = grid.centre(cubes.ijk)
    out, clamped, outside_part = [], [], {}
    for b, (head, tail) in enumerate(segments):
        steps = max(2, int(np.ceil(np.linalg.norm(tail - head) / (grid.h * 0.25))) + 1)
        # Just short of both ends: a joint on a cube face would otherwise give the parent one
        # cube of the child's side and shift the blend by half a cube.
        inset = min(0.25, 1e-3 * grid.h / max(np.linalg.norm(tail - head), 1e-12))
        pts = head + (tail - head) * np.linspace(inset, 1 - inset, steps)[:, None]
        cell = np.floor((pts - grid.origin) / grid.h).astype(np.int64)
        ok = ((cell >= 0) & (cell < np.array(grid.shape))).all(1)
        node = np.full(len(pts), cubes.n)
        node[ok] = cubes.index[tuple(cell[ok].T)]
        frac = float((node == cubes.n).mean())
        hit = np.unique(node[node < cubes.n])
        if not len(hit):
            # Bone fully outside: clamp to the single nearest solid cube, and say so.
            d = [((centres - p) ** 2).sum(1) for p in pts[::max(1, len(pts) // 16)]]
            d = np.min(d, axis=0)
            hit = np.array([int(d.argmin())])
            clamped.append((b, float(np.sqrt(d.min()))))
        elif frac > 0.05:
            outside_part[b] = round(frac, 3)
        out.append(hit)
    used = np.zeros(cubes.n, np.int32)
    for hit in out:
        used[hit] += 1
    return out, {"clamped": clamped, "partly_outside": outside_part, "shared_cubes": int((used > 1).sum())}


def fixed_values(n, sources):
    """Source cubes and the value each holds per bone. A cube crossed by k bones holds 1/k for each."""
    count = np.zeros(n, np.int32)
    for hit in sources:
        count[hit] += 1
    nodes = np.flatnonzero(count)
    row = np.full(n, -1)
    row[nodes] = np.arange(len(nodes))
    val = np.zeros((len(nodes), len(sources)), np.float32)
    for b, hit in enumerate(sources):
        val[row[hit], b] = 1.0 / count[hit]
    return nodes, val
