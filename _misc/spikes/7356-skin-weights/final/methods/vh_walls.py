# What it is: "Volume Weights" walls, part 1: the mesh surface as a wall between cubes (issue #7356).
# Must never: derive weights, falloffs or wall positions from distances through the cubes, or change Blender data.
"""A wall where the surface itself says so.

Along every grid line through cube centres the surface crossings are sorted and the winding
number is counted. A stretch with winding 0 between two crossings is air between two pieces
of material. A link is cut when such a stretch lies completely between its two cube centres:
two skins pass between them with air in between, however thin. Overlapping shells never reach
winding 0, so they stay one body. Lines that do not end at winding 0 (they went through a
hole) are not trusted and cut nothing.
"""
import numpy as np


def orientation(tri):
    """+1 for outward facing meshes, -1 for inside out ones, from the signed volume."""
    v = np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum()
    return -1.0 if v < 0 else 1.0


def crossings(grid, g, axis):
    """(line id, depth in cube units, winding step) of every ray/triangle crossing along one axis."""
    from vh_cubes import _ranges
    u, v = (axis + 1) % 3, (axis + 2) % 3
    nv = grid.shape[v]
    # The same jitter as the ray vote: rays exactly on a mesh edge would count twice.
    p = g[:, :, [u, v]] - np.array([0.5 + 1.37e-4, 0.5 + 2.91e-4])
    lo = np.maximum(np.ceil(p.min(1)).astype(np.int64), 0)
    hi = np.minimum(np.floor(p.max(1)).astype(np.int64), [grid.shape[u] - 1, nv - 1])
    n = np.maximum(hi - lo + 1, 0)
    keep = np.flatnonzero(n.prod(1) > 0)
    lines, depths, steps = [], [], []
    for s in range(0, len(keep), 2000):
        k = keep[s:s + 2000]
        idx, col = _ranges(lo[k], n[k])
        t = k[idx]
        a, b, c = p[t, 0], p[t, 1], p[t, 2]

        def side(x, y):
            return (y[:, 0] - x[:, 0]) * (col[:, 1] - x[:, 1]) - (y[:, 1] - x[:, 1]) * (col[:, 0] - x[:, 0])
        w0, w1, w2 = side(b, c), side(c, a), side(a, b)
        inside = ((w0 > 0) & (w1 > 0) & (w2 > 0)) | ((w0 < 0) & (w1 < 0) & (w2 < 0))
        t, col, w0, w1, w2 = t[inside], col[inside], w0[inside], w1[inside], w2[inside]
        area = w0 + w1 + w2
        depths.append((w0 * g[t, 0, axis] + w1 * g[t, 1, axis] + w2 * g[t, 2, axis]) / area)
        lines.append(col[:, 0] * nv + col[:, 1])
        steps.append(np.sign(area))
    if not lines:
        return np.empty(0, np.int64), np.empty(0), np.empty(0)
    return np.concatenate(lines), np.concatenate(depths), np.concatenate(steps)


def orient_pieces(tris, points, normals):
    """7356-review: turn loose pieces that are inside out (negative signed volume), faces and normals.
    A read a little below the skin then goes inwards. Open pieces are judged too: their volume sign is still
    right for sleeves and shirts; a flat sheet gets a sign without meaning, which changes nothing there."""
    label = np.arange(len(points))
    while True:                                    # smallest point number spreads over each piece
        low = label[tris].min(1)
        new = label.copy()
        for c in range(3):
            np.minimum.at(new, tris[:, c], low)
        new = new[new]
        if (new == label).all():
            break
        label = new
    p = points[tris]
    piece = label[tris[:, 0]]
    middle = np.zeros((len(points), 3))
    count = np.bincount(piece, minlength=len(points))
    for a in range(3):                             # measured from the piece's own middle, so open ends do little harm
        middle[:, a] = np.bincount(piece, p[:, :, a].mean(1), len(points)) / np.maximum(count, 1)
    p = p - middle[piece][:, None]
    vol = np.bincount(piece, np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])), len(points))
    turn = vol < 0
    tris = np.where(turn[piece][:, None], tris[:, ::-1], tris)
    normals = np.where(turn[label][:, None], -normals, normals)
    return tris, normals, int(turn[np.unique(piece)].sum())


def surface_cuts(grid, tri, eps=0.02, apart=None, overlap=0.0):
    """7356-review: `apart(p, q, joined)` says whether two points (one on each side of a contact) belong to
    bones that may be separated; None = always. `overlap` (cubes) = skins pushed into each other by up to
    this much also get a wall, in the middle of the shared stretch.

    Three boolean grids: cuts[a][c] = the link from cube c to its +a neighbour is a wall.

    eps (cubes): leaving is read this much early and entering this much late, so two skins that
    touch exactly, or overlap by less than 2 eps, still count as separate."""
    orient = orientation(tri)
    g = (tri - grid.origin) / grid.h
    cuts, info = [], {"air_gaps": 0, "lines_not_trusted": 0}
    air = np.zeros(grid.shape, np.int8)            # how many axes see this cube centre in enclosed air
    for axis in range(3):
        u, v = (axis + 1) % 3, (axis + 2) % 3
        na, nv = grid.shape[axis], grid.shape[v]
        cut = np.zeros(grid.shape, bool)
        line, depth, area = crossings(grid, g, axis)
        step = area * orient                       # +1 leaving the material, -1 entering it
        # 7356-review: eps only decides the ORDER of two skins. Used as the place of the skin as well, it also
        # marked healthy cubes just under any skin near other material as air, and cut them out of the body.
        order = np.lexsort((depth - eps * step, line))
        line, depth, step = line[order], depth[order], step[order]
        back = np.flatnonzero((line[1:] == line[:-1]) & (depth[1:] < depth[:-1]))    # overlap inside eps:
        depth[back] = depth[back + 1] = (depth[back] + depth[back + 1]) / 2           # both skins in its middle
        if len(line):
            first = np.r_[True, line[1:] != line[:-1]]
            start = np.flatnonzero(first)
            which = np.cumsum(first) - 1
            run = np.cumsum(step)
            run -= (run - step)[start][which]       # winding (negated) after each crossing, per line
            total = run[np.r_[start[1:], len(line)] - 1]
            info["lines_not_trusted"] += int((total != 0).sum())
            same = (line[1:] == line[:-1]) & (total[which[:-1]] == 0)
            gap = np.flatnonzero((run[:-1] == 0) & same)

            def where(k, d):
                """Position in space of depth d on the line of crossing k."""
                q = np.empty((len(k), 3))
                q[:, axis], q[:, u], q[:, v] = d, line[k] // nv + 0.5, line[k] % nv + 0.5
                return grid.origin + q * grid.h
            if apart is not None and len(gap):
                # Asked at three depths under the two skins; one "different bones" is enough. Right at the contact
                # the nearest bone is a toss-up, and a missing wall there is a leak, an extra one only a crease.
                keep = np.zeros(len(gap), bool)
                for deep in (0.5, 1.0, 2.0):
                    keep |= apart(where(gap, depth[gap] - deep), where(gap, depth[gap + 1] + deep), False)
                info["air_gaps_same_part"] = info.get("air_gaps_same_part", 0) + int((~keep).sum())
                gap = gap[keep]
            if overlap and len(line):
                # enter A, enter B, leave, leave: between the second and third crossing both skins hold material
                inside = -run                      # winding
                both = np.flatnonzero((inside[:-1] == 2) & (step[:-1] < 0) & (step[1:] > 0) & same
                                      & (depth[1:] - depth[:-1] < overlap))
                keep = apart(where(both, depth[both] - 1), where(both, depth[both + 1] + 1), True)
                both = both[keep]
                mid = np.floor((depth[both] + depth[both + 1]) / 2 - 0.5).astype(np.int64)
                ok = (mid >= 0) & (mid < na - 1)
                pos = [None] * 3
                pos[axis], pos[u], pos[v] = mid[ok], line[both[ok]] // nv, line[both[ok]] % nv
                cut[tuple(pos)] = True
                info["overlaps_cut"] = info.get("overlaps_cut", 0) + int(ok.sum())
            low = np.floor(depth[gap] - 0.5).astype(np.int64)
            # Centres inside any trusted air stretch: pockets the outside flood could not reach.
            count = np.clip(np.floor(depth[gap + 1] - 0.5).astype(np.int64), -1, na - 1) - np.clip(low, -1, na - 1)
            row = np.repeat(np.arange(len(gap)), count)
            along = np.clip(low, -1, na - 1)[row] + 1 + np.arange(count.sum()) - np.repeat(np.cumsum(count) - count, count)
            pos = [None] * 3
            pos[axis], pos[u], pos[v] = along, line[gap][row] // nv, line[gap][row] % nv
            air[tuple(pos)] += 1
            fits = (low == np.floor(depth[gap + 1] - 0.5).astype(np.int64)) & (low >= 0) & (low < na - 1)
            info["air_gaps"] += int(len(gap))
            gap, low = gap[fits], low[fits]
            pos = [None] * 3
            pos[axis], pos[u], pos[v] = low, line[gap] // nv, line[gap] % nv
            cut[tuple(pos)] = True
        cuts.append(cut)
    return cuts, air, info


def isolate(cubes, mask):
    """Remove every link of the marked cubes; without a link to a bone the solve drops them."""
    a = np.flatnonzero(mask[tuple(cubes.ijk.T)])
    cubes.w[a] = 0
    for d in range(6):
        b = cubes.nb[a, d]
        cubes.w[b[b < cubes.n], d ^ 1] = 0
    return len(a)


def apply_cuts(cubes, cuts, strength=0.0):
    """Set the conductance of cut links (both directions). Returns how many links were hit."""
    hit = 0
    for axis in range(3):
        a = np.flatnonzero(cuts[axis][tuple(cubes.ijk.T)])
        b = cubes.nb[a, axis * 2]
        a, b = a[b < cubes.n], b[b < cubes.n]
        cubes.w[a, axis * 2] *= strength
        cubes.w[b, axis * 2 + 1] *= strength
        hit += len(a)
    return hit
