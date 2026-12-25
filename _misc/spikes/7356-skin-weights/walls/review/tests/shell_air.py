# What it is: is the space between skin and an open shirt taken for air? Counts it per axis and prints one line (issue #7356).
# Must never: change bench data.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
sys.path.insert(0, os.path.join(WALLS, "..", "bench"))
from benchlib import cases as C
import vh_cubes, vh_walls
from mathutils.bvhtree import BVHTree
from mathutils import Vector
for name in args():
    c = C.load(name); tris, lab, pts, base = [], [], [], 0
    for k, p in enumerate(c["pieces"]):
        for f in p.faces:
            for i in range(1, len(f) - 1): tris.append((f[0] + base, f[i] + base, f[i + 1] + base)); lab.append(k)
        pts.append(p.co); base += len(p.co)
    pts = np.vstack(pts); pts = pts - (pts.min(0) + pts.max(0)) / 2; tris = np.array(tris); lab = np.array(lab); lo, hi = pts.min(0), pts.max(0); h = (hi - lo).max() / 320
    grid = vh_cubes.Grid(lo, hi, h); solid, _, _ = vh_cubes.fill(grid, pts[tris], 4, "centre")
    bt = [BVHTree.FromPolygons(pts.tolist(), tris[lab == k].tolist()) for k in range(len(c["pieces"]))]
    cuts, air, info = vh_walls.surface_cuts(grid, pts[tris], 0.02); bad = np.argwhere(solid & (air >= 1)); cc = grid.centre(bad)
    body, _, _ = vh_cubes.fill(grid, pts[tris[lab == 0]], 4, "centre")
    say(case=name, solid_cubes=int(solid.sum()), air_and_solid=len(bad), seen_by_axes=np.bincount(air[tuple(bad.T)], minlength=4).tolist(), torso=int(((cc[:, 2] < lo[2] + .82 * (hi - lo)[2]) & (cc[:, 2] > lo[2] + .5 * (hi - lo)[2])).sum()), outside_body_skin=int((~body[tuple(bad.T)]).sum()))
    # which axis
    g = (pts[tris] - grid.origin) / h
    for axis in range(3):
        line, depth, area = vh_walls.crossings(grid, g, axis)
        say(axis=axis, crossings=len(line), leaving=int((area > 0).sum()), entering=int((area < 0).sum()))
    sel = bad[(cc[:, 2] < lo[2] + .78 * (hi - lo)[2]) & (cc[:, 2] > lo[2] + .55 * (hi - lo)[2])]
    for ijk in sel[:: max(1, len(sel) // 6)][:6]:
        for axis in range(3):
            u, v = (axis + 1) % 3, (axis + 2) % 3; tr = np.arange(len(tris)); L, D, A = vh_walls.crossings(grid, g, axis); m = L == ijk[u] * grid.shape[v] + ijk[v]
            o = np.argsort(D[m]); seq = "".join("(" if a < 0 else ")" for a in A[m][o]); at = int((D[m] < ijk[axis] + .5).sum()); print("R   cube", ijk.tolist(), "axis", axis, seq[:at] + "*" + seq[at:])
