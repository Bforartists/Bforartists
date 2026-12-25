# What it is: compares the "air" marks of the wall code with a plain count per cube on closed bodies (issue #7356).
# Must never: change bench data.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
sys.path.insert(0, os.path.join(WALLS, "..", "bench"))
from benchlib import cases as C
import vh_cubes, vh_walls
for name in args():
    c = C.load(name); p = c["pieces"][0]; pts = p.co - (p.co.min(0) + p.co.max(0)) / 2; tris = np.array([(f[0], f[i], f[i + 1]) for f in p.faces for i in range(1, len(f) - 1)])
    lo, hi = pts.min(0), pts.max(0); h = (hi - lo).max() / 320; grid = vh_cubes.Grid(lo, hi, h); solid = vh_cubes.fill(grid, pts[tris], 4, "centre")[0]
    votes = vh_cubes.winding_votes(grid, pts[tris]); surface = vh_cubes.surface_cubes(grid, pts[tris]); reached = vh_cubes.flood_outside(surface)
    for eps in (0.0, 0.02):
        cuts, air, info = vh_walls.surface_cuts(grid, pts[tris], eps); g = (pts[tris] - grid.origin) / h
        slow = np.zeros(grid.shape, np.int8)
        for axis in range(3):
            u, v = (axis + 1) % 3, (axis + 2) % 3; L, D, A = vh_walls.crossings(grid, g, axis); o = np.lexsort((D, L)); L, D, A = L[o], D[o], A[o]
            st = np.flatnonzero(np.r_[True, L[1:] != L[:-1]]); en = np.r_[st[1:], len(L)]
            for a, b in zip(st, en):
                run = np.cumsum(A[a:b])
                if run[-1] != 0: continue
                for k in range(b - a - 1):
                    if run[k] == 0:
                        for i in range(int(np.floor(D[a + k] - .5)) + 1, int(np.floor(D[a + k + 1] - .5)) + 1):
                            q = [0, 0, 0]; q[axis], q[u], q[v] = i, L[a] // grid.shape[v], L[a] % grid.shape[v]; slow[tuple(q)] += 1
        s = solid
        say(case=name, eps=eps, solid=int(s.sum()), marked=int((s & (air > 0)).sum()), plain_count=int((s & (slow > 0)).sum()), differ=int((s & ((air > 0) != (slow > 0))).sum()))
        m = s & (air > 0); say(marked_inside_all_axes=int((m & (votes == 6)).sum()), votes=np.bincount(votes[m], minlength=7).tolist(), flood_pocket=int((m & ~reached & ~surface).sum()), surface=int((m & surface).sum()))
