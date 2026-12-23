# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA - flat rigs study: trial code, not a feature. Flat targets (picture planes with alpha, flat cut meshes, Grease Pencil strokes) for the rig kit.

The kit's limb finder measures thickness, and a flat piece has none. Here a flat target is read as what the artist SEES: every piece (a flat mesh object, or one stroke
of a Grease Pencil layer) becomes a mask on a common grid in the working plane (only the opaque pixels of a picture count). A limb is the chain of pieces that overlap
end to end, stopping at a much wider piece (the body); a joint is the middle of an overlap. A limb drawn as one piece gets its centre line from a walk over the mask:
the wrist at a narrow place, the elbow at the bend, else the part's proportions. Depth is never guessed: every joint lies on the working plane.

Nothing here runs at import. No GPU: the highlight is returned as plain triangles.
"""
import math
import time
import numpy as np
import bpy
from mathutils import Vector

CELL_MIN = 0.0025          # metres per grid cell
CELLS_MAX = 900            # cells along the longest side of one piece
CELLS_TYPICAL = 90         # BFA - review: at least this many cells along the middle-sized piece, else a character of 5 to 20 cm is a few cells wide
SPECK = 0.05               # BFA - review: separate islands of a picture smaller than this share of its largest one are stray pixels, not the drawing
ALPHA = 0.5                # a pixel counts as visible above this alpha
FLAT_REL = 0.005           # an object is flat when it is thinner than this share of its length (or 2 mm)
BODY_WIDTH = 1.7           # a neighbour this many times wider than the limb piece is the body, not the next segment
END_REACH = 1.9            # an overlap belongs to a piece's end when its middle is within this x the end radius of the end's centre
END_REACH_OTHER = 1.6      # ... and it must be at an end of the OTHER piece too (end to end), else a hand lying on a thigh joins the leg to the arm
END_RATIO = 1.6            # the two round ends of a joint have about the same radius (a thin hand on a wide thigh is no joint)
GAP = 1.0                  # pieces drawn a little short of each other still join: a gap up to this x the end radius
BEND_STRAIGHT = 10.0       # degrees: below this the limb counts as straight and the joint is nudged in the plane so the IK has a side
BEND_NUDGE = 0.02          # ... by this share of the limb length
COL_FILL = (1.0, 1.0, 1.0, 0.30)
COL_CHAIN = (0.25, 1.0, 0.45, 0.45)

_mask_cache = {}           # image name -> (size, bool array)
TIMES = dict(alpha_ms=0.0, scene_ms=0.0, find_ms=0.0)


# --------------------------------------------------------------------------------------------- what is flat, and its picture
def image_of(obj):
    """the picture that gives a mesh its visible shape: the image texture whose alpha is used, else the first image texture of the first material"""
    for slot in obj.material_slots:
        m = slot.material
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
    """bool (height, width), row 0 at the bottom: the visible pixels. Cached per image; an image with no alpha is visible everywhere."""
    w, h = img.size
    hit = _mask_cache.get(img.name)
    if hit is not None and hit[0] == (w, h):
        return hit[1]
    t0 = time.perf_counter()
    ch = img.channels
    px = np.empty(w * h * ch, np.float32)
    img.pixels.foreach_get(px)
    mask = (px[ch - 1::ch] > ALPHA).reshape(h, w) if ch == 4 else np.ones((h, w), bool)
    TIMES["alpha_ms"] = (time.perf_counter() - t0) * 1000.0
    _mask_cache[img.name] = ((w, h), mask)
    return mask


def _plane_of(P):
    """(normal, thickness, length) of a point cloud by its principal axes"""
    c = P.mean(axis=0)
    Q = P[::max(1, len(P) // 4000)] - c
    _u, _s, vt = np.linalg.svd(Q, full_matrices=False)
    n = vt[2] if len(vt) > 2 else np.cross(vt[0], vt[1])
    th = float(np.ptp((P - c) @ n))
    ln = float(np.ptp((P - c) @ vt[0]))
    return n, th, ln


def _mesh_data(dg, obj):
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
        if me.uv_layers.active is not None:
            uv = np.empty(len(me.loops) * 2, np.float32)
            me.uv_layers.active.uv.foreach_get("vector", uv)
            uv = uv.reshape(-1, 2)[tl.reshape(nt, 3)].astype(np.float64)
    finally:
        ev.to_mesh_clear()
    M = np.array(obj.matrix_world)
    P = co.reshape(n, 3).astype(np.float64) @ M[:3, :3].T + M[:3, 3]
    return P, tv.reshape(nt, 3), uv


def _gp_strokes(dg, obj):
    """[(layer name, stroke index, world points (N,3), cyclic)] of the evaluated drawings at the current frame"""
    out = []
    ev = obj.evaluated_get(dg)
    frame = bpy.context.scene.frame_current
    for layer in ev.data.layers:
        if layer.hide:
            continue
        fr = [f for f in layer.frames if f.frame_number <= frame]
        if not fr:
            continue
        dr = max(fr, key=lambda f: f.frame_number).drawing
        # BFA - review: a layer that hangs from an object or a bone is drawn there, not at its own local matrix
        MW = obj.matrix_world
        if layer.parent is not None:
            par = layer.parent.evaluated_get(dg)
            MW = (par.matrix_world @ par.pose.bones[layer.parent_bone].matrix if layer.parent_bone and par.pose else par.matrix_world) @ layer.matrix_parent_inverse
        ML = np.array(MW @ layer.matrix_local)
        for i, s in enumerate(dr.strokes):
            P = np.array([tuple(p.position) for p in s.points])
            if len(P) < 2:
                continue
            out.append((layer.name, i, P @ ML[:3, :3].T + ML[:3, 3], bool(s.cyclic) or bool(getattr(s, "fill_id", 0))))          # BFA - review: an open stroke with a fill is a solid shape on screen
    return out


def drop_specks(mask):
    """BFA - review: the islands of a mask (4-connected) that hold at least SPECK of the largest island's cells; stray pixels are left out. Runs of a row joined to the runs of
    the row above that touch them."""
    up, runs, prev = [], [], []

    def root(i):
        while up[i] != i:
            i = up[i]
        return i
    for j in range(mask.shape[0]):
        d = np.diff(np.concatenate(([0], mask[j].astype(np.int8), [0])))
        cur = []
        for a, b in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]):
            i = len(up)
            up.append(i)
            for a2, b2, i2 in prev:
                if a2 < b and a < b2:
                    up[root(i2)] = root(i)
            cur.append((a, b, i))
            runs.append((j, a, b, i))
        prev = cur
    size = {}
    for j, a, b, i in runs:
        size[root(i)] = size.get(root(i), 0) + int(b - a)
    if len(size) < 2:
        return mask
    least = SPECK * max(size.values())
    out = np.zeros_like(mask)
    for j, a, b, i in runs:
        if size[root(i)] >= least:
            out[j, a:b] = True
    return out


# --------------------------------------------------------------------------------------------- the grid
class Piece:
    def __init__(self, obj, key, depth):
        self.obj, self.key, self.depth = obj, key, depth
        self.i0 = self.j0 = 0
        self.mask = None

    @property
    def name(self):
        return self.obj if self.key is None else "%s/%s#%d" % (self.obj, self.key[0], self.key[1])


class Flat:
    """the flat pieces of the scene that lie parallel to one plane: u right, v up, n toward the viewer"""
    def __init__(self, dg, scene, n):
        t0 = time.perf_counter()
        self.n = np.array(n)
        up = np.array((0.0, 0.0, 1.0))
        if abs(self.n @ up) > 0.95:
            up = np.array((0.0, 1.0, 0.0))
        self.v = up - self.n * (up @ self.n)
        self.v /= np.linalg.norm(self.v)
        self.u = np.cross(self.v, self.n)
        raw = []                                                     # (piece, kind, data)
        for ob in scene.objects:
            if not ob.visible_get():
                continue
            if ob.type == 'MESH' and len(ob.data.polygons):
                P, tri, uv = _mesh_data(dg, ob)
                if len(P) < 3 or not len(tri):
                    continue
                pn, th, ln = _plane_of(P)
                if th > max(0.002, FLAT_REL * ln) or abs(pn @ self.n) < 0.99:
                    continue
                raw.append((Piece(ob.name, None, float(np.mean(P @ self.n))), "mesh", (P, tri, uv, image_of(ob))))
            elif ob.type == 'GREASEPENCIL':
                for li, (lname, si, P, cyc) in enumerate(_gp_strokes(dg, ob)):
                    if np.ptp(P @ self.n) > 0.01:
                        continue
                    # 2D drawing order: later layers are drawn over earlier ones; a tiny step keeps that order in the pick
                    raw.append((Piece(ob.name, (lname, si), float(np.mean(P @ self.n)) + li * 1e-7), "stroke", (P, cyc)))
        pts = [d[0] for _p, _k, d in raw]
        size = max((float(np.ptp(p @ self.u)) for p in pts), default=1.0)
        size = max(size, max((float(np.ptp(p @ self.v)) for p in pts), default=1.0))
        sides = sorted(max(float(np.ptp(p @ self.u)), float(np.ptp(p @ self.v))) for p in pts) or [1.0]
        self.cell = max(min(CELL_MIN, sides[len(sides) // 2] / CELLS_TYPICAL), size / CELLS_MAX)          # BFA - review: relative to the drawing, not 2.5 mm for every size
        self.pieces = []
        for piece, kind, data in raw:
            self._raster(piece, kind, data)
            if piece.mask is not None and piece.mask.sum() >= 4:
                self.pieces.append(piece)
        TIMES["scene_ms"] = (time.perf_counter() - t0) * 1000.0

    def uv2(self, P):
        return np.stack([P @ self.u, P @ self.v], axis=-1)

    def world(self, q, depth):
        return Vector(self.u * q[0] + self.v * q[1] + self.n * depth)

    def _grid(self, Q, pad=0.0):
        c = self.cell
        lo = np.floor((Q.min(axis=0) - pad) / c).astype(int)
        hi = np.ceil((Q.max(axis=0) + pad) / c).astype(int)
        xs = (np.arange(lo[0], hi[0] + 1) + 0.5) * c
        ys = (np.arange(lo[1], hi[1] + 1) + 0.5) * c
        return lo, xs, ys

    def _raster(self, piece, kind, data):
        if kind == "mesh":
            P, tri, uv, img = data
            Q = self.uv2(P)
            lo, xs, ys = self._grid(Q)
            mask = np.zeros((len(ys), len(xs)), bool)
            am = alpha_mask(img) if (img is not None and uv is not None and img.size[0]) else None
            for t, (a, b, c_) in enumerate(tri):
                A, B, C = Q[a], Q[b], Q[c_]
                mn, mx = np.minimum(np.minimum(A, B), C), np.maximum(np.maximum(A, B), C)
                x0, x1 = np.searchsorted(xs, mn[0] - 1e-9), np.searchsorted(xs, mx[0] + 1e-9)
                y0, y1 = np.searchsorted(ys, mn[1] - 1e-9), np.searchsorted(ys, mx[1] + 1e-9)
                if x1 <= x0 or y1 <= y0:
                    continue
                X, Y = np.meshgrid(xs[x0:x1], ys[y0:y1])
                den = (B[1] - C[1]) * (A[0] - C[0]) + (C[0] - B[0]) * (A[1] - C[1])
                if abs(den) < 1e-14:
                    continue
                w0 = ((B[1] - C[1]) * (X - C[0]) + (C[0] - B[0]) * (Y - C[1])) / den
                w1 = ((C[1] - A[1]) * (X - C[0]) + (A[0] - C[0]) * (Y - C[1])) / den
                w2 = 1 - w0 - w1
                inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
                if am is not None:
                    st = w0[..., None] * uv[t, 0] + w1[..., None] * uv[t, 1] + w2[..., None] * uv[t, 2]
                    h, w = am.shape
                    ix = np.clip((st[..., 0] * w).astype(int), 0, w - 1)
                    iy = np.clip((st[..., 1] * h).astype(int), 0, h - 1)
                    inside &= am[iy, ix]
                mask[y0:y1, x0:x1] |= inside
            if am is not None:
                mask = drop_specks(mask)
        else:
            P, cyc = data
            Q = self.uv2(P)
            lo, xs, ys = self._grid(Q, pad=0.006)
            X, Y = np.meshgrid(xs, ys)
            mask = np.zeros(X.shape, bool)
            if cyc and len(Q) >= 3:                                    # a closed stroke: its fill (even-odd)
                for (ax, ay), (bx, by) in zip(Q, np.roll(Q, -1, axis=0)):
                    if ay == by:
                        continue
                    cross = ((ay > Y) != (by > Y)) & (X < (bx - ax) * (Y - ay) / (by - ay) + ax)
                    mask ^= cross
            else:                                                      # an open line: 6 mm wide
                for (ax, ay), (bx, by) in zip(Q[:-1], Q[1:]):
                    dx, dy = bx - ax, by - ay
                    L2 = max(dx * dx + dy * dy, 1e-12)
                    t = np.clip(((X - ax) * dx + (Y - ay) * dy) / L2, 0, 1)
                    mask |= np.hypot(X - ax - t * dx, Y - ay - t * dy) <= 0.006
        piece.i0, piece.j0, piece.mask = int(lo[0]), int(lo[1]), mask

    # ----------------------------------------------------------------------------------------- picking
    def at(self, piece, q, grow=0):
        i = int(math.floor(q[0] / self.cell)) - piece.i0
        j = int(math.floor(q[1] / self.cell)) - piece.j0
        h, w = piece.mask.shape
        sub = piece.mask[max(j - grow, 0):max(min(j + grow + 1, h), 0), max(i - grow, 0):max(min(i + grow + 1, w), 0)]
        return bool(sub.any())

    def pick(self, origin, direction):
        """(piece, world hit, distance along the ray) of the nearest VISIBLE piece on the ray, else None"""
        o, d = np.array(origin), np.array(direction)
        dn = d @ self.n
        if abs(dn) < 0.2:
            return None
        best = None
        for p in self.pieces:
            t = (p.depth - o @ self.n) / dn
            if t < 0:
                continue
            x = o + d * t
            if self.at(p, (x @ self.u, x @ self.v)) and (best is None or t < best[2]):
                best = (p, Vector(x), t)
        return best

    def cells(self, piece):
        j, i = np.nonzero(piece.mask)
        return np.stack([(i + piece.i0 + 0.5) * self.cell, (j + piece.j0 + 0.5) * self.cell], axis=1)

    def overlap(self, a, b):
        """(number of shared cells, their middle) of two pieces"""
        x0, x1 = max(a.i0, b.i0), min(a.i0 + a.mask.shape[1], b.i0 + b.mask.shape[1])
        y0, y1 = max(a.j0, b.j0), min(a.j0 + a.mask.shape[0], b.j0 + b.mask.shape[0])
        if x1 <= x0 or y1 <= y0:
            return 0, None
        m = a.mask[y0 - a.j0:y1 - a.j0, x0 - a.i0:x1 - a.i0] & b.mask[y0 - b.j0:y1 - b.j0, x0 - b.i0:x1 - b.i0]
        n = int(m.sum())
        if not n:
            return 0, None
        j, i = np.nonzero(m)
        return n, np.array(((i.mean() + x0 + 0.5) * self.cell, (j.mean() + y0 + 0.5) * self.cell))

    def shape(self, piece):
        """the long axis of a piece and its two ends: centre of the round end, its radius, the outermost point"""
        if hasattr(piece, "_shape"):
            return piece._shape
        P = self.cells(piece)
        c = P.mean(axis=0)
        _u, _s, vt = np.linalg.svd(P - c, full_matrices=False)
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
        hw = float(np.median(mids))
        ends = []
        for tip, sign in ((t0, 1.0), (t1, -1.0)):
            r = hw
            for _ in range(3):                               # the radius of the round end: the half width one radius in from the outermost point
                r = slice_at(tip + sign * min(r, L / 2), 1.5 * self.cell)[0] or r
            r = min(r, L / 2)
            off = slice_at(tip + sign * r, 1.5 * self.cell)[1]
            perp = np.array((-a[1], a[0]))
            ends.append(dict(c=c + a * (tip + sign * r) + perp * off, r=float(r), tip=c + a * tip + perp * off))
        piece._shape = dict(centre=c, axis=a, length=float(L), half=hw, ends=ends, area=float(len(P)) * self.cell ** 2)
        return piece._shape


def _dist(a, b):
    return float(np.linalg.norm(a - b))


# --------------------------------------------------------------------------------------------- the chain of pieces
def _neighbours(F, piece, end, taken):
    """pieces that overlap `piece` at its end `end`: [(shared cells, middle, piece)], most shared first"""
    S = F.shape(piece)
    E = S["ends"][end]
    out, near = [], []
    for q in F.pieces:
        if q is piece or q in taken or _body_between(F, piece, q):
            continue
        n, mid = F.overlap(piece, q)
        Q = F.shape(q)
        if n >= 4 and _dist(mid, E["c"]) <= END_REACH * E["r"] and _dist(mid, E["c"]) < _dist(mid, S["ends"][1 - end]["c"]):
            e_q = min(Q["ends"], key=lambda e: _dist(mid, e["c"]) / e["r"])
            if _is_body(F, q, S["half"]) or (_dist(mid, e_q["c"]) <= END_REACH_OTHER * e_q["r"] and max(e_q["r"], E["r"]) <= END_RATIO * min(e_q["r"], E["r"])):
                out.append((n, mid, q))
        elif not n and Q["half"] <= BODY_WIDTH * S["half"]:
            for e in Q["ends"]:                                      # end to end with a small gap between the drawings
                gap = _dist(E["tip"], e["tip"])
                if gap <= GAP * E["r"] and _dist(e["c"], E["c"]) > E["r"] and max(e["r"], E["r"]) <= END_RATIO * min(e["r"], E["r"]):
                    near.append((0, (E["tip"] + e["tip"]) / 2, q))
    if not any(not _is_body(F, q, S["half"]) for _n, _m, q in out):          # a gap only counts when nothing overlaps at this end
        out += near
    return sorted(out, key=lambda x: -x[0])


def _is_body(F, piece, limb_half):
    return F.shape(piece)["half"] > BODY_WIDTH * limb_half


def _body_between(F, a, b):
    """BFA - review: in a side view the near arm lies in front of the body and the far arm behind it, shoulder on shoulder: two pieces with the body between them in depth are two limbs"""
    lo, hi = sorted((a.depth, b.depth))
    w = max(F.shape(a)["half"], F.shape(b)["half"])
    return any(lo + 1e-5 < q.depth < hi - 1e-5 and F.shape(q)["half"] > BODY_WIDTH * w and F.overlap(q, a)[0] and F.overlap(q, b)[0] for q in F.pieces if q is not a and q is not b)


def chain_of(F, start):
    """-> (pieces root first, joints between them (2D), body piece or None at the root, index of the root end of the first piece)"""
    half = F.shape(start)["half"]
    taken = [start]
    arms = []
    for end in (0, 1):
        cur, e, got, body = start, end, [], None
        for _ in range(6):
            nb = _neighbours(F, cur, e, taken)
            half = F.shape(cur)["half"]          # BFA - review: against the piece at hand, not the first one: seen from a foot a thigh is no body
            big = [x for x in nb if _is_body(F, x[2], half)]
            small = [x for x in nb if not _is_body(F, x[2], half)]
            if big:
                body = big[0]
            if not small:
                break
            n, mid, q = small[0]
            taken.append(q)
            qs = F.shape(q)
            far = 0 if _dist(mid, qs["ends"][0]["c"]) > _dist(mid, qs["ends"][1]["c"]) else 1
            got.append((q, mid, far))
            cur, e = q, far
        arms.append(dict(got=got, body=body, last=(cur, e)))
    a, b = arms
    if (a["body"] is None) != (b["body"] is None):
        root = 0 if a["body"] is not None else 1
    else:
        root = 0 if F.shape(a["last"][0])["ends"][a["last"][1]]["r"] >= F.shape(b["last"][0])["ends"][b["last"][1]]["r"] else 1
    r, t = arms[root], arms[1 - root]
    pieces = [x[0] for x in reversed(r["got"])] + [start] + [x[0] for x in t["got"]]
    mids = [x[1] for x in reversed(r["got"])] + [x[1] for x in t["got"]]
    rp, re = r["last"]
    tp, te = t["last"]
    return dict(pieces=pieces, mids=mids, body=(r["body"][2] if r["body"] else None), root=F.shape(rp)["ends"][re], tip=F.shape(tp)["ends"][te])


# --------------------------------------------------------------------------------------------- one piece: the centre line
def centre_line(F, piece, root_end):
    """walks the mask from the root end; -> (points (2D), half widths, arc lengths) in bins about one half width long"""
    S = F.shape(piece)
    m = np.pad(piece.mask, 1)
    E = S["ends"][root_end]
    P = F.cells(piece)
    a = S["axis"] * (1.0 if root_end == 0 else -1.0)
    t = (P - E["tip"]) @ a
    start = t <= t.min() + 1.5 * F.cell
    j, i = np.nonzero(piece.mask)
    d = np.full(m.shape, np.inf)
    d[j[start] + 1, i[start] + 1] = 0.0
    shifts = [(dy, dx, math.hypot(dy, dx) * F.cell) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy]
    for _ in range(4000):
        new = d.copy()
        for dy, dx, w in shifts:
            np.minimum(new, np.roll(d, (dy, dx), (0, 1)) + w, out=new)
        new[~m] = np.inf
        new[d == 0] = 0.0
        if np.array_equal(new, d):
            break
        d = new
    dv = d[j + 1, i + 1]
    ok = np.isfinite(dv)
    L = float(dv[ok].max())
    w = max(0.6 * S["half"], 3 * F.cell)
    nb = max(6, int(L / w))
    bi = np.minimum((dv[ok] / L * nb).astype(int), nb - 1)
    pts, half = [], []
    for k in range(nb):
        sel = bi == k
        if sel.sum() < 3:
            continue
        pts.append(P[ok][sel].mean(axis=0))
        half.append(float(sel.sum()) * F.cell ** 2 / (L / nb) / 2)
    pts = [E["c"]] + [p for p in pts if (p - E["c"]) @ a > 0.3 * E["r"] or _dist(p, E["c"]) > E["r"]]
    half = [E["r"]] + half[len(half) - (len(pts) - 1):]
    far = S["ends"][1 - root_end]
    pts = [p for p in pts if _dist(p, far["tip"]) > 0.6 * far["r"]] + [far["tip"]]
    half = half[:len(pts) - 1] + [far["r"]]
    arc = [0.0]
    for p, q in zip(pts, pts[1:]):
        arc.append(arc[-1] + _dist(p, q))
    return pts, half, arc


def _at_arc(pts, arc, s):
    for k in range(len(arc) - 1):
        if arc[k + 1] >= s:
            f = (s - arc[k]) / max(arc[k + 1] - arc[k], 1e-9)
            return pts[k] + (pts[k + 1] - pts[k]) * f
    return pts[-1]


def split_single(F, piece, body, fs):
    """joints of a limb drawn as one piece -> (four 2D joints, notes)"""
    S = F.shape(piece)
    if body is not None:
        mid = F.overlap(piece, body)[1]
        root = 0 if _dist(mid, S["ends"][0]["c"]) <= _dist(mid, S["ends"][1]["c"]) else 1
        why = "the end at the body is the root"
    else:
        root = 0 if S["ends"][0]["r"] >= S["ends"][1]["r"] else 1
        why = "the thicker end is the root"
    pts, half, arc = centre_line(F, piece, root)
    L = arc[-1]
    s_w = (1.0 - fs["hand_frac"]) * L
    notes = dict(root=why, wrist="the part's proportion", elbow="the part's proportion")
    # the wrist: a narrow place in the last third with a wider part after it
    win = [k for k in range(1, len(pts) - 1) if 0.62 * L <= arc[k] <= 0.9 * L]
    if win:
        k = min(win, key=lambda k: half[k])
        after = max(half[k + 1:])
        before = max(half[max(0, k - 3):k])
        if after > 1.12 * half[k] and before > 1.03 * half[k]:
            s_w, notes["wrist"] = arc[k], "the narrow place"
    s_e = fs["elbow_frac"] * s_w
    step = 0.15 * L
    best, ang = None, 0.0
    for k in range(1, len(pts) - 1):
        if not 0.3 * s_w <= arc[k] <= 0.75 * s_w:
            continue
        a, b, c = _at_arc(pts, arc, arc[k] - step), pts[k], _at_arc(pts, arc, min(arc[k] + step, s_w))
        v0, v1 = b - a, c - b
        if np.linalg.norm(v0) < 1e-6 or np.linalg.norm(v1) < 1e-6:
            continue
        g = math.degrees(math.acos(max(-1.0, min(1.0, float(v0 @ v1 / np.linalg.norm(v0) / np.linalg.norm(v1))))))
        if g > ang:
            best, ang = k, g
    notes["bend_degrees"] = round(ang, 1)
    if best is not None and ang >= 25.0:           # only a clear bend: a gentle curve has no corner to find
        s_e, notes["elbow"] = arc[best], "the bend"
    joints = [pts[0], _at_arc(pts, arc, s_e), _at_arc(pts, arc, s_w), pts[-1]]
    return joints, half, notes


# --------------------------------------------------------------------------------------------- the finder
def find(F, piece, variant, fs, leg):
    """-> dict(ok, reason, joints2d, radii, pieces, notes) for the limb that the piece under the cursor belongs to"""
    t0 = time.perf_counter()
    S = F.shape(piece)
    if S["length"] < 1.4 * 2 * S["half"]:
        short = True
    else:
        short = False
    C = chain_of(F, piece)
    ps = C["pieces"]
    wide = [q for q in F.pieces if q is not piece and _is_body(F, q, S["half"]) and F.overlap(piece, q)[0] >= 4]
    if len(ps) == 1 and short and not wide:
        return dict(ok=False, reason="no limb here: a short piece with nothing joined to it")
    notes = dict(pieces=[p.name for p in ps], body=C["body"].name if C["body"] else None)
    if len(ps) == 1:
        if S["half"] * 3.0 > S["length"]:
            return dict(ok=False, reason="no limb here: this looks like the body (drop on an arm or a leg)")
        joints, radii, n2 = split_single(F, piece, C["body"], fs)
        notes.update(n2)
        kind = "one piece"
    else:
        ps = ps[:3]
        mids = C["mids"][:len(ps) - 1]
        root = C["root"]["c"]
        if len(ps) == 3:
            end = C["tip"]["tip"] if len(C["pieces"]) == 3 else F.shape(ps[2])["ends"][0]["tip"]
            joints = [root, mids[0], mids[1], end]
        else:
            end = C["tip"]
            joints = [root, mids[0], end["c"], end["tip"]]
        radii = [F.shape(p)["half"] for p in ps]
        kind = "%d pieces" % len(ps)
    # the bend: the middle joint of a straight limb is nudged IN the plane, away from the body's middle line, so the IK has a side
    a, b, c = joints[0], joints[1], joints[2]
    v0, v1 = b - a, c - b
    g = math.degrees(math.acos(max(-1.0, min(1.0, float(v0 @ v1 / max(np.linalg.norm(v0) * np.linalg.norm(v1), 1e-12))))))
    notes["bend_degrees_joints"] = round(g, 1)
    notes["nudged"] = False
    if g < BEND_STRAIGHT:
        ax = (c - a) / max(np.linalg.norm(c - a), 1e-12)
        perp = np.array((-ax[1], ax[0]))
        mid_u = F.shape(C["body"])["centre"][0] if C["body"] is not None else 0.0
        if perp[0] * (a[0] - mid_u) < 0:
            perp = -perp
        length = float(np.linalg.norm(b - a) + np.linalg.norm(c - b))
        foot = a + ax * float((b - a) @ ax)
        joints = [a, foot + perp * BEND_NUDGE * length, c] + list(joints[3:])
        notes["nudged"] = True
    TIMES["find_ms"] = (time.perf_counter() - t0) * 1000.0
    return dict(ok=True, reason="", joints=joints, radii=radii, pieces=ps, notes=notes, kind=kind)


# --------------------------------------------------------------------------------------------- the highlight: area fill
def fill_triangles(F, piece):
    """the visible shape of a piece as triangles (two per run of cells in a row), a hair toward the viewer. No outline and no wire."""
    c = F.cell
    m = np.pad(piece.mask, ((0, 0), (1, 1))).astype(np.int8)
    d = np.diff(m, axis=1)
    j, i0 = np.nonzero(d == 1)
    _j, i1 = np.nonzero(d == -1)
    x0, x1 = (i0 + piece.i0) * c, (i1 + piece.i0) * c
    y0, y1 = (j + piece.j0) * c, (j + piece.j0 + 1) * c
    quad = np.stack([np.stack([x0, y0], 1), np.stack([x1, y0], 1), np.stack([x1, y1], 1), np.stack([x0, y0], 1), np.stack([x1, y1], 1), np.stack([x0, y1], 1)], 1).reshape(-1, 2)
    w = quad[:, :1] * F.u + quad[:, 1:] * F.v + F.n * (piece.depth + 0.0006)
    return w.astype(np.float32)


# --------------------------------------------------------------------------------------------- the drop
_scene_cache = [None, None]        # (signature, Flat)


def _signature(scene):
    sig = []
    for o in scene.objects:
        if o.type in ('MESH', 'GREASEPENCIL') and o.visible_get():
            sig.append((o.name, o.type, tuple(round(x, 5) for row in o.matrix_world for x in row), len(o.data.vertices) if o.type == 'MESH' else len(o.data.layers)))
    return (tuple(sig), scene.frame_current)


def scene_of(dg, scene, direction, hits=()):
    """the flat pieces seen along `direction`; the working plane faces the viewer, snapped to a world axis plane"""
    d = np.array(Vector(direction).normalized())
    k = int(np.argmax(np.abs(d)))
    n = np.zeros(3)
    n[k] = -1.0 if d[k] > 0 else 1.0
    for h in hits:          # BFA - review: a flat mesh under the cursor says itself which way the character faces (a character on a turned plane)
        if h["obj"] is not None and h["obj"].type == 'MESH' and len(h["obj"].data.vertices) < 20000:
            P = _mesh_data(dg, h["obj"])[0]
            pn, th, ln = _plane_of(P)
            if th <= max(0.002, FLAT_REL * ln) and abs(pn @ d) > 0.5 and abs(pn @ n) < 0.9999:
                n = np.round(pn * (-1.0 if pn @ d > 0 else 1.0), 6)
            break
    sig = (_signature(scene), tuple(n))
    if _scene_cache[0] != sig:
        _scene_cache[0], _scene_cache[1] = sig, Flat(dg, scene, n)
    return _scene_cache[1]


def clear():
    _scene_cache[0] = _scene_cache[1] = None
    _mask_cache.clear()


def guess_for(dg, scene, variant, fs, leg, names, origin, direction, hits=(), allowed=None):
    """A Guess (the shape guess.py's dicts have, plus 'flat') when the nearest visible thing on the ray is a flat piece, else None. hits: the kit's mesh ray hits (a solid,
    non-flat mesh in front of the flat piece keeps the 3D finder)."""
    F = scene_of(dg, scene, direction, hits)
    if not F.pieces:
        return None
    hit = F.pick(origin, direction)
    flat_names = set(p.obj for p in F.pieces)
    body_t = next(((h["location"] - Vector(origin)).dot(Vector(direction).normalized()) for h in hits if h["obj"] is not None and h["obj"].name not in flat_names), None)
    if hit is None or (body_t is not None and body_t < hit[2] - 0.01):
        return None
    piece, at, _t = hit
    if allowed and piece.key is None and piece.obj not in allowed:
        return None
    r = find(F, piece, variant, fs, leg)
    if not r["ok"]:
        return dict(failed=True, reason=r["reason"], piece=piece.name, obj=piece.obj, fill=fill_triangles(F, piece), at=at)
    depth = float(np.median([p.depth for p in r["pieces"]]))
    pts = [F.world(q, depth) for q in r["joints"]]
    arc = [0.0]
    for a, b in zip(pts, pts[1:]):
        arc.append(arc[-1] + (b - a).length)
    targets = []
    for p in r["pieces"]:
        ob = bpy.data.objects[p.obj]
        if ob not in targets:
            targets.append(ob)
    fill = {}
    for p in r["pieces"]:
        t = fill_triangles(F, p)
        fill[p.obj] = np.concatenate([fill[p.obj], t]) if p.obj in fill else t
    rad = [r["radii"][min(i, len(r["radii"]) - 1)] for i in range(len(pts))]
    return dict(kind="flat", text="flat %s, %s: please check" % ("drawing" if piece.key else "pieces", r["kind"]), confidence=0.6, joints=[(n, p, s) for n, p, s in zip(names, pts, arc)],
                points=pts, radii=rad, targets=targets, notes=dict(r["notes"], cell_mm=round(F.cell * 1000, 2)), hinted=r["notes"]["nudged"], length=arc[-1], root_end=r["notes"].get("root", "body"),
                flat=dict(plane=[list(F.n), depth], pieces=[(p.obj, list(p.key) if p.key else None) for p in r["pieces"]], fill=fill))


# --------------------------------------------------------------------------------------------- attaching
def _segment_bones(rig, deform_names, joints):
    """one deform bone per segment of the placed chain: the one whose head is at the segment's start (the longer one when two start there: not the twist half)"""
    out = []
    MW = rig.matrix_world
    for a, b in zip(joints, joints[1:]):
        def cost(n):
            bone = rig.data.bones[n]
            h, t = MW @ bone.head_local, MW @ bone.tail_local
            return (h - a).length + abs((t - a).normalized().dot((b - a).normalized()) - 1.0) - 0.01 * (t - h).length
        out.append(min(deform_names, key=cost))
    return out


def parent_keep(obj, rig, bone):
    mw = obj.matrix_world.copy()
    obj.parent = rig
    obj.parent_type = 'BONE'
    obj.parent_bone = bone
    obj.matrix_parent_inverse.identity()
    bpy.context.view_layer.update()
    pb = rig.pose.bones[bone]
    from mathutils import Matrix
    base = rig.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.length, 0))          # bone parenting hangs at the tail
    obj.matrix_parent_inverse = base.inverted()
    obj.matrix_world = mw


def attach_pieces(rig, deform_names, joints, pieces, skip=()):
    """flat pieces to the bones of their own segment, by chain order (not by nearest distance: overlapping pieces are nearer to the wrong bone)"""
    bones = _segment_bones(rig, deform_names, joints)
    out = {}
    for i, (name, _key) in enumerate(pieces):
        if name in skip:          # BFA - review: switched off in the adjust mode, or not in the selection
            continue
        ob = bpy.data.objects[name]
        b = bones[min(i, len(bones) - 1)]
        if len(pieces) == 1:
            out[name] = dict(bones=bones, how="weights", info=skin_strip(ob, rig, bones, joints))
        else:
            parent_keep(ob, rig, b)
            out[name] = dict(bones=[b], how="bone parent")
    return out


def chain_weights(P, joints, band):
    """weights of points (N,3) over the segments of a joint chain: 1 on the own segment, blended linearly across `band[k]` metres at joint k. The arc position of a
    point is read on the nearest segment."""
    J = [np.array(j) for j in joints]
    arcs = [0.0]
    for a, b in zip(J, J[1:]):
        arcs.append(arcs[-1] + float(np.linalg.norm(b - a)))
    best = np.full(len(P), np.inf)
    s = np.zeros(len(P))
    for k, (a, b) in enumerate(zip(J, J[1:])):
        d = b - a
        L = float(np.linalg.norm(d))
        t = (P - a) @ d / (L * L)
        tc = np.clip(t, 0 if k else -1.0, 1 if k < len(J) - 2 else 2.0)
        dist = np.linalg.norm(P - a - tc[:, None] * d, axis=1)
        sel = dist < best
        best[sel] = dist[sel]
        s[sel] = arcs[k] + tc[sel] * L
    n = len(J) - 1
    W = np.zeros((len(P), n))
    W[:, 0] = 1.0
    for k in range(1, n):
        f = np.clip((s - arcs[k] + band[k - 1]) / (2 * band[k - 1]), 0, 1)
        moved = W[:, :k].sum(axis=1) * f
        W[:, :k] *= (1 - f)[:, None]
        W[:, k] += moved
    return W


def subdivide_to(obj, cuts):
    """a picture on a single quad cannot bend: cut it into a grid (UVs follow)"""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def skin_strip(obj, rig, bones, joints):
    made = None
    if len(obj.data.vertices) < 100:
        subdivide_to(obj, 40)
        made = "cut into a grid of %d vertices" % len(obj.data.vertices)
    M = np.array(obj.matrix_world)
    co = np.array([tuple(v.co) for v in obj.data.vertices])
    P = co @ M[:3, :3].T + M[:3, 3]
    seg = [(joints[i + 1] - joints[i]).length for i in range(len(joints) - 1)]
    W = chain_weights(P, joints, [0.18 * min(seg[k], seg[k + 1]) for k in range(len(seg) - 1)])
    for k, b in enumerate(bones):
        g = obj.vertex_groups.get(b) or obj.vertex_groups.new(name=b)
        for i in np.nonzero(W[:, k] > 1e-4)[0]:
            g.add([int(i)], float(W[i, k]), 'REPLACE')
    md = obj.modifiers.new("Rig kit (flat)", 'ARMATURE')
    md.object = rig
    return dict(vertices=len(co), cut=made)


def gp_layer_parent(obj, rig, pairs):
    """Grease Pencil, one layer per piece: the layer hangs from the bone (layer parent + parent bone), kept in place. pairs: [(layer name, bone)]"""
    out = {}
    for lname, bone in pairs:
        layer = obj.data.layers[lname]
        local = None
        if layer.parent is not None:          # BFA - review: a layer that hung from something else is drawn elsewhere than its own transform says: that place goes into its transform
            q = layer.parent
            W = q.matrix_world @ q.pose.bones[layer.parent_bone].matrix if layer.parent_bone and q.pose else q.matrix_world
            local = obj.matrix_world.inverted() @ W @ layer.matrix_parent_inverse @ layer.matrix_local
        layer.parent = rig
        layer.parent_bone = bone          # setting the bone also stores the inverse (read-only from Python), so the drawing stays where it is
        if local is not None:
            layer.translation, layer.rotation, layer.scale = local.to_translation(), local.to_euler(), local.to_scale()
        out[lname] = bone
    obj.data.update_tag()
    bpy.context.view_layer.update()
    return out


def _drawing(layer):
    """BFA - review: the drawing shown at the current frame (it was the first one: a rig built on a later drawing moved nothing)"""
    fr = [f for f in layer.frames if f.frame_number <= bpy.context.scene.frame_current] or list(layer.frames)[:1]
    return max(fr, key=lambda f: f.frame_number).drawing


def strokes_on(obj, pieces):
    """BFA - review: {(layer, stroke): index of the piece it lies on}: at least 85 % of its points inside the piece's shape (3 cells of slack); on two pieces at once, the one it covers best"""
    F = _scene_cache[1]
    if F is None:
        return {}
    by = {(p.key[0], p.key[1]): p for p in F.pieces if p.obj == obj.name and p.key}
    limb = [by.get(tuple(k)) for _o, k in pieces]
    if any(p is None for p in limb):
        return {}
    # the piece under the cursor may be only its ink line: the largest shape drawn on it (its fill) stands for the segment, so that a fold line inside it is found too
    strokes = [(lname, si, F.uv2(P)) for lname, si, P, _c in _gp_strokes(bpy.context.evaluated_depsgraph_get(), obj)]
    share = lambda p, Q: sum(F.at(p, q, grow=3) for q in Q) / len(Q)
    solid = [max([p] + [by[(n, si)] for n, si, Q in strokes if (n, si) in by and share(p, Q) >= 0.85], key=lambda x: F.shape(x)["area"]) for p in limb]
    out = {}
    for lname, si, Q in strokes:
        s = [(share(p, Q), -F.shape(p)["area"], -i) for i, p in enumerate(solid)]
        best = max(s)
        if best[0] >= 0.85:
            out[(lname, si)] = -best[2]
    for i, (_o, k) in enumerate(pieces):
        out[tuple(k)] = i
    return out


def gp_weights(obj, rig, strokes, joints=None, bones=None):
    """Grease Pencil, an Armature modifier and weights per point. strokes: [(layer name, stroke index, bone or None)]; bone None: weights along the chain `bones`."""
    used = set()
    for lname, si, bone in strokes:
        dr = _drawing(obj.data.layers[lname])
        st = dr.strokes[si]
        off = sum(len(dr.strokes[i].points) for i in range(si))
        idx = list(range(off, off + len(st.points)))
        if bone is not None:
            if bone not in obj.vertex_groups:
                obj.vertex_groups.new(name=bone)
            dr.set_vertex_weights(bone, idx, [1.0] * len(idx))
            used.add(bone)
        else:
            M = np.array(obj.matrix_world)
            P = np.array([tuple(p.position) for p in st.points]) @ M[:3, :3].T + M[:3, 3]
            seg = [(joints[i + 1] - joints[i]).length for i in range(len(joints) - 1)]
            W = chain_weights(P, joints, [0.18 * min(seg[k], seg[k + 1]) for k in range(len(seg) - 1)])
            for k, b in enumerate(bones):
                if b not in obj.vertex_groups:
                    obj.vertex_groups.new(name=b)
                sel = np.nonzero(W[:, k] > 1e-4)[0]
                dr.set_vertex_weights(b, [int(off + i) for i in sel], [float(W[i, k]) for i in sel])
                used.add(b)
    md = next((m for m in obj.modifiers if m.type == 'GREASE_PENCIL_ARMATURE' and m.object == rig), None)
    if md is None:
        md = obj.modifiers.new("Rig kit (flat)", 'GREASE_PENCIL_ARMATURE')
        md.object = rig
        md.use_vertex_groups = True
        md.use_bone_envelopes = False
    obj.data.update_tag()
    return dict(groups=sorted(used))


def attach_gp(rig, deform_names, joints, pieces, mode="auto"):
    """pieces: [(object, [layer, stroke])]. One layer per piece: layer parents. Several strokes on one layer: weights, a stroke per bone. One stroke: weights along the chain."""
    bones = _segment_bones(rig, deform_names, joints)
    obj = bpy.data.objects[pieces[0][0]]
    layers = [k[0] for _o, k in pieces]
    if len(pieces) == 1:
        return dict(how="weights along the chain", **gp_weights(obj, rig, [(layers[0], pieces[0][1][1], None)], joints=joints, bones=bones))
    # BFA - review: a drawn piece is a fill, its ink line and details. A layer whose strokes all lie on its piece hangs from the bone as a whole (every frame goes with it); else every
    # stroke that lies on a piece gets that piece's bone, on the drawing of the current frame.
    own = strokes_on(obj, pieces)
    per_layer = len(set(layers)) == len(layers) and all(own.get((n, si)) == i for i, n in enumerate(layers) for si in range(len(_drawing(obj.data.layers[n]).strokes)))
    if own and not per_layer:
        return dict(how="weights, one bone per stroke", **gp_weights(obj, rig, [(n, si, bones[min(i, len(bones) - 1)]) for (n, si), i in sorted(own.items())]))
    if per_layer and mode != "weights":
        return dict(how="layer parent", layers=gp_layer_parent(obj, rig, [(n, bones[min(i, len(bones) - 1)]) for i, n in enumerate(layers)]))
    return dict(how="weights, one bone per stroke", **gp_weights(obj, rig, [(k[0], k[1], bones[min(i, len(bones) - 1)]) for i, (_o, k) in enumerate(pieces)]))


def attach(rig, deform_names, joints, pieces, skip=()):
    """joints: world Vectors of the placed chain (root..tip); pieces: the guess's [(object, key)] in chain order"""
    deform = [n for n in deform_names if n in rig.data.bones]
    if pieces[0][1] is not None:
        return attach_gp(rig, deform, joints, pieces)
    return attach_pieces(rig, deform, joints, pieces, skip)
