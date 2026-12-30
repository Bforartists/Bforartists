# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Reading flat cutout characters (#7201): a flat character is read as what the artist SEES, not by thickness.

A "piece" is one flat part of a character: a flat mesh object (a picture plane counts only where its picture is
visible), or one loose part of such a mesh. Every piece becomes a mask on one grid in the character's plane (u right,
v up, n toward the viewer). For a character that leans or lies in its plane the same pieces are laid on a second grid
turned with the body (Flat.turned), so that "up" and "side" mean the body's own everywhere. Depth
is never guessed from a ray: it is the depth of the pieces.

Invariants:
  * an object is flat only when EVERY loose part of it is flat (and, to be read, parallel to the plane): a 3D mesh with
    a flat part stays a 3D mesh and takes the 3D path;
  * nothing here runs at import, nothing needs the GPU, nothing changes the scene;
  * reads are cached. A cache holds numbers, never a reference to anything in the file. It goes stale when the
    dependency graph reports an edit (see the handlers below), and is emptied on undo, on a change of frame, on file
    load and by clear() at the start of every drag, so a repainted picture is read again.

The limb logic is in flat_chain.py. Grease Pencil and curves are not read: a flat character is made of meshes.
"""
import math
import time
import numpy as np
import bpy
from bpy.app.handlers import persistent
from mathutils import Vector

CELL_MIN = 0.0025          # metres per grid cell ...
# ... but at least this many cells along the middle-sized piece (a 5 cm character must not be a few cells wide)
CELLS_TYPICAL = 90
CELLS_MAX = 900            # and at most this many along the whole character
# a shape needs some pixels above this alpha (or above 0.8 of the picture's own strongest alpha, for a faint wash) ...
ALPHA_SEED = 0.5
# ... and grows from them down to this share of that value (soft edges are kept, a weak halo is not)
ALPHA_GROW = 0.6
SPECK = 0.05               # an island smaller than this share of the largest one of the same picture is a stray speck
FLAT_REL = 0.005           # flat: thinner than this share of the length ...
# ... or than 2 mm, on an object of 10 cm and more: a small one gets this share of its size, so that a miniature or a
# 3D character scaled down is not taken for a drawing
FLAT_FLOOR, FLOOR_REL = 0.002, 0.02
SHEET_MAX = 0.25           # a Solidify modifier may give a sheet this share of its width and it stays a cutout
PARALLEL = 0.985           # a piece belongs to the plane when its normal is within about 10 degrees of the plane's
PARTS_MAX = 120            # a mesh with more loose parts than this is not a cutout
# a piece longer than this many times the middle-sized one is a background: it does not set the grid, and only its part
# behind the others is read
REGION = 6.0
# a mesh larger than this with a box that is not thin is not read at all (3D scenes stay cheap)
BIG_VERTS = 20000

# keys are session_uid, not names: an object deleted and another made under its name must not get its reading
_mask_cache = {}           # image session_uid -> (size, bool array)
_flatness = {}             # object session_uid -> (signature, list of loose parts (see flat_parts) or None)
_scene_cache = dict(key=None, sig=None, flat=None)
# object or mesh session_uid -> the number of the last dependency graph update that changed it
_touched = {}
_count = dict(update=0, shading=0)          # updates seen so far, and the last one that changed a material or picture
TIMES = dict(alpha_ms=0.0, scene_ms=0.0, find_ms=0.0)


# --------------------------------------------------------------------------------------------- islands
def components(mask):
    """the 8-connected islands of a mask -> (runs [(row, x0, x1, island)], number of islands)"""
    m = np.zeros((mask.shape[0], mask.shape[1] + 2), np.int8)
    m[:, 1:-1] = mask
    d = np.diff(m, axis=1)
    r0, a = np.nonzero(d == 1)
    _r1, b = np.nonzero(d == -1)
    up = list(range(len(a)))

    def root(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    rows = {}
    for k, j in enumerate(r0.tolist()):
        rows.setdefault(j, []).append(k)
    al, bl = a.tolist(), b.tolist()
    for j, ks in rows.items():
        prev = rows.get(j - 1)
        if not prev:
            continue
        p = 0
        for k in ks:
            while p < len(prev) and bl[prev[p]] < al[k]:
                p += 1
            q = p
            while q < len(prev) and al[prev[q]] <= bl[k]:
                x, y = root(k), root(prev[q])
                if x != y:
                    up[x] = y
                q += 1
    lab, names = [], {}
    for k in range(len(al)):
        lab.append(names.setdefault(root(k), len(names)))
    return list(zip(r0.tolist(), al, bl, lab)), len(names)


def keep_islands(grow, seed):
    """the islands of `grow` that hold a `seed` pixel and are not specks"""
    runs, n = components(grow)
    if not n:
        return grow
    size, seeded = [0] * n, [False] * n
    for j, a, b, k in runs:
        size[k] += b - a
        if not seeded[k] and seed[j, a:b].any():
            seeded[k] = True
    least = SPECK * max((s for s, ok in zip(size, seeded) if ok), default=0)
    out = np.zeros_like(grow)
    for j, a, b, k in runs:
        if seeded[k] and size[k] >= least:
            out[j, a:b] = True
    return out


# ----------------------------------------------------------------------- what is flat, and its picture
def image_of(obj, slot=None):
    """the picture that gives a mesh its visible shape: the image texture whose alpha is used, else the first image
    texture of the first material that has one"""
    for s in obj.material_slots:
        m = s.material
        if m is None or m.node_tree is None:
            continue
        nodes = [n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image is not None]
        for n in nodes:
            if n.outputs["Alpha"].is_linked:
                return n.image
        if nodes:
            return nodes[0].image
    return None


def alpha_mask(img):
    """bool (height, width), row 0 at the bottom: the visible pixels, with hysteresis. An image with no alpha is visible
    everywhere."""
    w, h = img.size
    hit = _mask_cache.get(img.session_uid)
    if hit is not None and hit[0] == (w, h):
        return hit[1]
    t0 = time.perf_counter()
    ch = img.channels
    if ch != 4:
        mask = np.ones((h, w), bool)
    else:
        px = np.empty(w * h * ch, np.float32)
        img.pixels.foreach_get(px)
        a = px[3::4]
        some = a[::5]
        some = some[some > 0.02]
        top = float(np.percentile(some, 98)) if len(some) else 1.0
        hi = max(0.08, min(ALPHA_SEED, 0.8 * top))
        lo = max(0.05, ALPHA_GROW * hi)
        a = a.reshape(h, w)
        mask = keep_islands(a > lo, a >= hi)
    TIMES["alpha_ms"] = (time.perf_counter() - t0) * 1000.0
    _mask_cache[img.session_uid] = ((w, h), mask)
    return mask


def plane_of(P):
    """(normal, thickness, length, width) of a point cloud by its principal axes"""
    c = P.mean(axis=0)
    Q = P[::max(1, len(P) // 3000)] - c
    _u, _s, vt = np.linalg.svd(Q, full_matrices=False)
    n = vt[2] if len(vt) > 2 else np.cross(vt[0], vt[1])
    th = float(np.ptp((P - c) @ n))
    ln = float(np.ptp((P - c) @ vt[0]))
    wd = float(np.ptp((P - c) @ vt[1])) if len(vt) > 1 else 0.0
    return n, th, ln, wd


def mesh_data(dg, obj):
    """(world points, triangles, uv per triangle corner or None) of the evaluated mesh"""
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    try:
        n = len(me.vertices)
        co = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("co", co)
        me.calc_loop_triangles()
        nt = len(me.loop_triangles)
        tv = np.empty(nt * 3, np.int32)
        me.loop_triangles.foreach_get("vertices", tv)
        tl = np.empty(nt * 3, np.int32)
        me.loop_triangles.foreach_get("loops", tl)
        uv = None
        if me.uv_layers.active is not None and nt:
            uv = np.empty(len(me.loops) * 2, np.float32)
            me.uv_layers.active.uv.foreach_get("vector", uv)
            uv = uv.reshape(-1, 2)[tl.reshape(nt, 3)].astype(np.float64)
    finally:
        ev.to_mesh_clear()
    M = np.array(obj.matrix_world)
    P = co.reshape(n, 3).astype(np.float64) @ M[:3, :3].T + M[:3, 3]
    return P, tv.reshape(nt, 3), uv


def loose_labels(n, tri):
    """the loose part of every vertex (the smallest vertex index of the part)"""
    lab = np.arange(n)
    while True:
        low = lab[tri].min(axis=1)
        new = lab.copy()
        for k in range(3):
            np.minimum.at(new, tri[:, k], low)
        new = new[new]
        if np.array_equal(new, lab):
            return lab
        lab = new


def signature_of(obj):
    """what makes a reading of this object stale. Moved points keep the counts, so the update numbers are part of it"""
    me = obj.data
    return (tuple(round(x, 5) for row in obj.matrix_world for x in row), len(me.vertices), len(me.polygons),
            me.session_uid, _touched.get(obj.session_uid, 0), _touched.get(me.session_uid, 0))


def sheet_thickness(obj):
    """how thick the Solidify modifiers make a sheet, in world units (0 without one)"""
    t = sum(abs(m.thickness) for m in obj.modifiers if m.type == 'SOLIDIFY' and m.show_viewport)
    return t * max(abs(x) for x in obj.matrix_world.to_scale())


def flat_parts(dg, obj):
    """[(vertex indices, triangle indices, unit normal, points, tri, uv)] of the loose parts when the object is a flat
    cutout (every part flat), else None"""
    if obj.type != 'MESH' or not len(obj.data.polygons):
        return None
    sig = signature_of(obj)
    hit = _flatness.get(obj.session_uid)
    if hit is not None and hit[0] == sig:
        return hit[1]
    out = None
    box = np.array([tuple(c) for c in obj.bound_box])
    dim = np.ptp(box, axis=0) * np.abs(np.array(obj.matrix_world.to_scale()))
    thick = dim.min() > 0.02 * dim.max()
    # the count of the evaluated mesh is asked before its points are copied out: a subdivided body of 680 000 vertices
    # took a third of a second to copy, at every drag, only to be found solid
    count = max(len(obj.data.vertices), len(obj.evaluated_get(dg).data.vertices))
    if not (count > BIG_VERTS and thick):
        P, tri, uv = mesh_data(dg, obj)
        # the evaluated mesh counts too: a Multires body of 10 000 vertices has 677 000 of them, and naming the loose
        # parts of that many takes seconds
        solid = len(P) > BIG_VERTS and thick
        if len(P) >= 3 and len(tri) and not solid:
            lab = loose_labels(len(P), tri)
            roots = np.unique(lab[tri[:, 0]])
            if len(roots) <= PARTS_MAX:
                out = []
                sheet = sheet_thickness(obj)
                floor = min(FLAT_FLOOR, FLOOR_REL * float(dim.max()))
                for r in roots:
                    vi = np.nonzero(lab == r)[0]
                    ti = np.nonzero(lab[tri[:, 0]] == r)[0]
                    n, th, ln, wd = plane_of(P[vi])
                    # a long thin rod (a tail, a stick) is as thick as it is wide: no sheet, whatever its length;
                    # a cutout given some thickness stays a cutout, a sheet made as thick as a block does not
                    if th > max(floor, min(FLAT_REL * ln, SHEET_MAX * wd)) + min(sheet, SHEET_MAX * wd):
                        out = None
                        break
                    out.append((vi, ti, n, P, tri, uv))
    _flatness[obj.session_uid] = (sig, out)
    return out


def is_flat(obj):
    """True for a flat cutout (the kit's white highlight of such an object would be the picture's whole rectangle)"""
    if obj is None or obj.type != 'MESH':
        return False
    return flat_parts(bpy.context.evaluated_depsgraph_get(), obj) is not None


def normal_for(dg, hits, direction):
    """the normal of the working plane, toward the viewer, from the nearest mesh on the ray when that is a flat cutout
    seen at more than a grazing angle; else None"""
    d = np.array(Vector(direction).normalized())
    first = next((h for h in hits if h["obj"] is not None and h["obj"].type == 'MESH'), None)
    if first is None:
        return None
    parts = flat_parts(dg, first["obj"])
    if not parts:
        return None
    n = max(parts, key=lambda p: len(p[0]))[2]
    n = n / np.linalg.norm(n)
    if abs(n @ d) < 0.3:
        return None
    return np.round(n * (-1.0 if n @ d > 0 else 1.0), 6)


# --------------------------------------------------------------------------------------------- the grid
class Piece:
    def __init__(self, obj, part, depth):
        self.obj, self.part, self.depth = obj, part, depth
        self.i0 = self.j0 = 0
        self.mask = None
        self._shape = self._cells = self._tri = None

    @property
    def id(self):
        return self.obj if self.part is None else "%s#%d" % (self.obj, self.part)


class Flat:
    """the flat pieces of the scene parallel to one plane: u right, v up, n toward the viewer"""

    def __init__(self, dg, scene, n):
        t0 = time.perf_counter()
        self.n = np.array(n, float)
        self.n /= np.linalg.norm(self.n)
        up = np.array((0.0, 0.0, 1.0))
        if abs(self.n @ up) > 0.95:
            up = np.array((0.0, 1.0, 0.0))
        self.v = up - self.n * (up @ self.n)
        self.v /= np.linalg.norm(self.v)
        self.u = np.cross(self.v, self.n)
        # +1 when the character's left is towards +u (+X, or the viewer's right where the plane has no X). Kept from the
        # upright axes: a grid turned with a leaning body must not change which side is called left
        self.sign = -1.0 if self.u[0] < -0.1 else 1.0
        self.turn = None          # the body's up in the upright (u, v), on a grid turned with a leaning body
        raw = []
        order = 0
        for ob in scene.objects:
            if ob.type != 'MESH' or not ob.visible_get():
                continue
            parts = flat_parts(dg, ob)
            if not parts or any(abs(p[2] @ self.n) < PARALLEL for p in parts):
                continue
            img = image_of(ob)
            # the picture's visible pixels, taken once: a turned grid is laid from these numbers, without the file
            am = alpha_mask(img) if (img is not None and img.size[0]) else None
            for k, (vi, ti, _pn, P, tri, uv) in enumerate(parts):
                order += 1
                # equal depth: the later object is drawn over the earlier one
                depth = float(np.mean(P[vi] @ self.n)) + order * 1e-7
                raw.append((ob.name, k if len(parts) > 1 else None, depth,
                            P, tri[ti], uv[ti] if uv is not None else None, am if uv is not None else None))
        self._raw = raw
        self._lay()
        TIMES["scene_ms"] = (time.perf_counter() - t0) * 1000.0

    def _lay(self):
        """the pieces on the grid of the axes u, v"""
        raw = self._raw
        sides = sorted(max(float(np.ptp(P[t] @ self.u)), float(np.ptp(P[t] @ self.v)))
                       for _o, _k, _d, P, t, _uv, _a in raw) or [1.0]
        every = [P[np.unique(t)] for _o, _k, _d, P, t, _uv, _a in raw]
        size = 1.0
        # a large picture behind the character must not set the cell size: a 20 m backdrop made cells of 22 mm, too
        # coarse to read a limb
        self.region = None
        if every:
            small = [q for q in every if max(float(np.ptp(q @ self.u)),
                                             float(np.ptp(q @ self.v))) <= REGION * sides[len(sides) // 2]]
            all_ = np.concatenate(small)
            if len(small) < len(every):
                q = self.uv2(all_)
                pad = 0.1 * float(np.ptp(q, axis=0).max())
                self.region = (q.min(axis=0) - pad, q.max(axis=0) + pad)
            size = max(float(np.ptp(all_ @ self.u)), float(np.ptp(all_ @ self.v)))
        self.cell = max(min(CELL_MIN, sides[len(sides) // 2] / CELLS_TYPICAL), size / CELLS_MAX, 1e-6)
        self.pieces = []
        for name, k, depth, P, tri, uv, am in raw:
            piece = Piece(name, k, depth)
            self._raster(piece, P, tri, uv, am)
            if piece.mask.sum() >= 12:
                self.pieces.append(piece)
        self.by_id = {p.id: p for p in self.pieces}
        self._over = {}
        self.cache = {}          # flat_chain's per-scene results (groups, medians)

    def turned(self, up):
        """the same pieces on a grid whose v is `up`, a unit vector in (u, v). Kept with this reading, so it goes stale
        with it"""
        key = (round(float(up[0]), 6), round(float(up[1]), 6))
        kept = self.cache.setdefault("turned", {})
        if key not in kept:
            F = Flat.__new__(Flat)
            F.n, F.sign, F._raw, F.turn = self.n, self.sign, self._raw, key
            F.v = self.u * key[0] + self.v * key[1]
            F.v /= np.linalg.norm(F.v)
            F.u = np.cross(F.v, F.n)
            F._lay()
            kept[key] = F
        return kept[key]

    def axis_of(self, piece):
        """(centre, covariance) of a piece's area in (u, v). From the triangles where no picture cuts them: they turn
        exactly with the character, the cells of the grid only to within a cell"""
        for name, k, _d, P, tri, _uv, am in self._raw:
            if (name, k) == (piece.obj, piece.part) and am is None:
                T = self.uv2(P)[tri]
                e, g = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
                area = np.abs(e[:, 0] * g[:, 1] - e[:, 1] * g[:, 0]) / 2
                if area.sum() <= 0.0:
                    break
                c = (T.mean(axis=1) * area[:, None]).sum(axis=0) / area.sum()
                T = T - c
                s = T.sum(axis=1)
                cov = np.einsum("t,tvi,tvj->ij", area, T, T) + np.einsum("t,ti,tj->ij", area, s, s)
                return c, cov / (12.0 * area.sum())
        Q = self.cells(piece)
        c = Q.mean(axis=0)
        return c, (Q - c).T @ (Q - c) / len(Q)

    def uv2(self, P):
        return np.stack([P @ self.u, P @ self.v], axis=-1)

    def q_of(self, point):
        p = np.array(point)
        return np.array((p @ self.u, p @ self.v))

    def world(self, q, depth):
        return Vector(self.u * q[0] + self.v * q[1] + self.n * depth)

    def _raster(self, piece, P, tri, uv, am):
        c = self.cell
        Q = self.uv2(P)
        used = Q[np.unique(tri)]
        lo, hi = used.min(axis=0), used.max(axis=0)
        if self.region is not None:
            lo, hi = np.minimum(np.maximum(lo, self.region[0]), self.region[1]), np.maximum(
                np.minimum(hi, self.region[1]), self.region[0])
        lo, hi = np.floor(lo / c).astype(int), np.ceil(hi / c).astype(int)
        xs = (np.arange(lo[0], hi[0] + 1) + 0.5) * c
        ys = (np.arange(lo[1], hi[1] + 1) + 0.5) * c
        mask = np.zeros((len(ys), len(xs)), bool)
        for t, (a, b, c_) in enumerate(tri):
            A, B, C = Q[a], Q[b], Q[c_]
            mn, mx = np.minimum(np.minimum(A, B), C), np.maximum(np.maximum(A, B), C)
            x0, x1 = np.searchsorted(xs, mn[0] - 1e-9), np.searchsorted(xs, mx[0] + 1e-9)
            y0, y1 = np.searchsorted(ys, mn[1] - 1e-9), np.searchsorted(ys, mx[1] + 1e-9)
            if x1 <= x0 or y1 <= y0:
                continue
            den = (B[1] - C[1]) * (A[0] - C[0]) + (C[0] - B[0]) * (A[1] - C[1])
            if abs(den) < 1e-16:
                continue
            X, Y = xs[x0:x1][None, :], ys[y0:y1][:, None]
            w0 = ((B[1] - C[1]) * (X - C[0]) + (C[0] - B[0]) * (Y - C[1])) / den
            w1 = ((C[1] - A[1]) * (X - C[0]) + (A[0] - C[0]) * (Y - C[1])) / den
            w2 = 1 - w0 - w1
            inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
            if am is not None:
                h, w = am.shape
                s = w0 * uv[t, 0, 0] + w1 * uv[t, 1, 0] + w2 * uv[t, 2, 0]
                r = w0 * uv[t, 0, 1] + w1 * uv[t, 1, 1] + w2 * uv[t, 2, 1]
                ix = np.clip((s * w).astype(int), 0, w - 1)
                iy = np.clip((r * h).astype(int), 0, h - 1)
                inside &= am[iy, ix]
            mask[y0:y1, x0:x1] |= inside
        piece.i0, piece.j0, piece.mask = int(lo[0]), int(lo[1]), mask

    # ----------------------------------------------------------------------------------------- masks
    def at(self, piece, q, grow=0):
        i = int(math.floor(q[0] / self.cell)) - piece.i0
        j = int(math.floor(q[1] / self.cell)) - piece.j0
        h, w = piece.mask.shape
        sub = piece.mask[max(j - grow, 0):max(min(j + grow + 1, h), 0), max(i - grow, 0):max(min(i + grow + 1, w), 0)]
        return bool(sub.any())

    def pick_all(self, origin, direction):
        """[(distance, piece, world point)] of every VISIBLE piece on the ray, nearest first"""
        o, d = np.array(origin), np.array(direction)
        dn = d @ self.n
        if abs(dn) < 0.2:
            return []
        out = []
        for p in self.pieces:
            t = (p.depth - o @ self.n) / dn
            if t < 0:
                continue
            x = o + d * t
            if self.at(p, (x @ self.u, x @ self.v)):
                out.append((float(t), p, Vector(x)))
        return sorted(out, key=lambda h: h[0])

    def cells(self, piece):
        if piece._cells is None:          # asked many times per mouse move on a character of many pieces
            j, i = np.nonzero(piece.mask)
            piece._cells = np.stack([(i + piece.i0 + 0.5) * self.cell, (j + piece.j0 + 0.5) * self.cell], axis=1)
        return piece._cells

    def union(self, pieces):
        """one mask of several pieces (a segment)"""
        if len(pieces) == 1:
            return pieces[0]
        i0, j0 = min(p.i0 for p in pieces), min(p.j0 for p in pieces)
        i1 = max(p.i0 + p.mask.shape[1] for p in pieces)
        j1 = max(p.j0 + p.mask.shape[0] for p in pieces)
        u = Piece("+".join(p.id for p in pieces), None, max(p.depth for p in pieces))
        u.i0, u.j0, u.mask = i0, j0, np.zeros((j1 - j0, i1 - i0), bool)
        for p in pieces:
            u.mask[p.j0 - j0:p.j0 - j0 + p.mask.shape[0], p.i0 - i0:p.i0 - i0 + p.mask.shape[1]] |= p.mask
        return u

    def overlap(self, a, b):
        """(number of shared cells, their world-plane points (N, 2) or None) of two masks"""
        key = (a.obj, a.part, b.obj, b.part)
        hit = self._over.get(key)
        if hit is not None:
            return hit
        x0, x1 = max(a.i0, b.i0), min(a.i0 + a.mask.shape[1], b.i0 + b.mask.shape[1])
        y0, y1 = max(a.j0, b.j0), min(a.j0 + a.mask.shape[0], b.j0 + b.mask.shape[0])
        out = (0, None)
        if x1 > x0 and y1 > y0:
            m = a.mask[y0 - a.j0:y1 - a.j0, x0 - a.i0:x1 - a.i0] & b.mask[y0 - b.j0:y1 - b.j0, x0 - b.i0:x1 - b.i0]
            j, i = np.nonzero(m)
            if len(i) >= 4:
                out = (len(i), np.stack([(i + x0 + 0.5) * self.cell, (j + y0 + 0.5) * self.cell], axis=1))
        self._over[key] = out
        return out

    def shape(self, piece):
        """the long axis of a mask and its two ends: centre of the round end, its radius, the outermost point"""
        if piece._shape is not None:
            return piece._shape
        P = self.cells(piece)
        c = P.mean(axis=0)
        _u, _s, vt = np.linalg.svd(P[::max(1, len(P) // 20000)] - c, full_matrices=False)
        a = vt[0]
        t = (P - c) @ a
        s = (P - c) @ np.array((-a[1], a[0]))
        t0, t1 = t.min() - self.cell / 2, t.max() + self.cell / 2
        L = t1 - t0

        def slice_at(x, half):
            m = np.abs(t - x) <= half
            if not m.any():
                return 0.0, 0.0
            return (s[m].max() - s[m].min() + self.cell) / 2, (s[m].max() + s[m].min()) / 2
        mids = [slice_at(t0 + L * f, self.cell)[0] for f in (0.3, 0.4, 0.5, 0.6, 0.7)]
        hw = float(np.median(mids)) or float(np.abs(s).max())
        ends = []
        for tip, sign in ((t0, 1.0), (t1, -1.0)):
            r = hw
            # the radius of the round end: the half width one radius in from the outermost point
            for _ in range(3):
                r = slice_at(tip + sign * min(r, L / 2), 1.5 * self.cell)[0] or r
            r = min(r, L / 2)
            off = slice_at(tip + sign * r, 1.5 * self.cell)[1]
            perp = np.array((-a[1], a[0]))
            ends.append(dict(c=c + a * (tip + sign * r) + perp * off,
                        r=float(max(r, self.cell)), tip=c + a * tip + perp * off))
        piece._shape = dict(centre=c, axis=a, t0=float(t0), length=float(
            L), half=hw, ends=ends, area=float(len(P)) * self.cell ** 2)
        return piece._shape

    def triangles(self, piece, lift=0.0006):
        """the visible shape as triangles (two per run of cells in a row), a hair toward the viewer. No outline and no
        wire."""
        if piece._tri is not None and piece._tri[0] == lift:
            return piece._tri[1]
        c = self.cell
        m = np.pad(piece.mask, ((0, 0), (1, 1))).astype(np.int8)
        d = np.diff(m, axis=1)
        j, i0 = np.nonzero(d == 1)
        _j, i1 = np.nonzero(d == -1)
        x0, x1 = (i0 + piece.i0) * c, (i1 + piece.i0) * c
        y0, y1 = (j + piece.j0) * c, (j + piece.j0 + 1) * c
        quad = np.stack([np.stack([x0, y0], 1), np.stack([x1, y0], 1), np.stack([x1, y1], 1), np.stack(
            [x0, y0], 1), np.stack([x1, y1], 1), np.stack([x0, y1], 1)], 1).reshape(-1, 2)
        w = quad[:, :1] * self.u + quad[:, 1:] * self.v + self.n * (piece.depth + lift)
        piece._tri = (lift, w.astype(np.float32))
        return piece._tri[1]


# --------------------------------------------------------------------------------------------- the cached scene
def _signature(scene):
    return tuple((o.session_uid,) + signature_of(o) for o in scene.objects if o.type == 'MESH' and o.visible_get())


def scene_of(dg, scene, n):
    """the flat reading of the scene for the plane with normal n, made again only when something it read has changed"""
    # walking every object costs milliseconds in a large scene: with the handlers on, it is only done after an update
    watched = _on_update in bpy.app.handlers.depsgraph_update_post
    key = (_count["update"], scene.session_uid, bpy.context.view_layer.name, tuple(np.round(n, 4)))
    if watched and _scene_cache["key"] == key:
        return _scene_cache["flat"]
    sig = (_signature(scene), key[1:], _count["shading"])
    if _scene_cache["sig"] != sig:
        _scene_cache.update(sig=sig, flat=Flat(dg, scene, n))
    _scene_cache["key"] = key
    return _scene_cache["flat"]


def clear():
    _scene_cache.update(key=None, sig=None, flat=None)
    _mask_cache.clear()
    _flatness.clear()


# --------------------------------------------------------------------------------------------- what makes a read stale
@persistent
def _on_update(_scene, depsgraph):
    _count["update"] += 1
    if not (_flatness or _mask_cache or _scene_cache["flat"]):
        return          # nothing is kept, so nothing can go stale: a large scene does not pay for it
    for u in depsgraph.updates:
        i = u.id.original
        if isinstance(i, bpy.types.Mesh) or (isinstance(i, bpy.types.Object)
                                             and (u.is_updated_geometry or u.is_updated_transform)):
            _touched[i.session_uid] = _count["update"]
        elif isinstance(i, (bpy.types.Material, bpy.types.Image, bpy.types.NodeTree)):
            _count["shading"] = _count["update"]
            if isinstance(i, bpy.types.Image):
                _mask_cache.pop(i.session_uid, None)


@persistent
def _on_replaced(*_args):
    """undo, redo and file load put other data under the same objects; a change of frame moves and bends them without
    a dependency graph update being reported to _on_update"""
    _count["update"] += 1          # for what other modules keep by this count (mirror.py's surfaces)
    clear()
    _touched.clear()
    from . import mirror          # mirror imports modules that import this one
    if mirror._surfaces:          # large: what was read of an object that is gone (another file) goes with it
        there = {o.session_uid for o in bpy.data.objects}
        for uid in [uid for uid in mirror._surfaces if uid not in there]:
            del mirror._surfaces[uid]


def _handlers():
    h = bpy.app.handlers
    return (h.depsgraph_update_post, _on_update), (h.undo_post, _on_replaced), (h.redo_post, _on_replaced), \
        (h.load_post, _on_replaced), (h.frame_change_post, _on_replaced)


def register():
    for where, fn in _handlers():
        where.append(fn)


def unregister():
    for where, fn in _handlers():
        if fn in where:
            where.remove(fn)
    from . import mirror
    for kept in (mirror._surfaces, mirror._piece_points, mirror._family):
        kept.clear()
    _on_replaced()
