# SPDX-License-Identifier: GPL-2.0-or-later
"""View-independent limb finder (round 3 of #7178). Replaces the ray walk of tube.py, which depended on the view.

Idea: measure the mesh, not the view. For a surface vertex the ray from just under the surface along the inverted normal hits the
opposite side: its length is the local thickness, its midpoint a medial point (a point on the limb's axis). A limb is a connected
patch of the surface whose thickness stays similar; the body is where the thickness jumps. The cursor only picks the starting
face. Steps:
  1. LimbCache (once per target mesh, at drag start): vertex positions, normals, adjacency, a BVH tree of the evaluated mesh.
     The inward rays go to this tree only (other objects never count). Thickness and medial point are computed lazily, only for
     the vertices the growth visits.
  2. grow(): breadth-first growth over the mesh edges from the seed face. A vertex joins while its thickness stays below
     JUMP x the running median of the patch and below a local step limit against the vertex it was reached from. Vertices that
     fail are the junction ring (the root side). Thin parts (fingers) stay in: only an upper limit exists.
  3. centre_line(): distance of every patch vertex from the junction ring (edge lengths, vectorised Bellman-Ford), binned;
     the medial points of a bin are averaged, the radii too; lightly smoothed. Root at the junction, tip at the far end.
     Without a junction (a floating limb) the ends come from the principal axis and the thicker end is the root.
  4. joints: tube.plan_joints (bends above 15 degrees first, else the part's proportions), then the bend hint for the IK arm.
Pure functions and a cache class, no UI, no GPU. World space at the interface, local space inside.
"""
import math
import time
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import tube

JUMP = 1.8                 # a vertex thicker than this x the running median of the patch is the body (task)
STEP_LIMIT = 1.5           # ... or thicker than this x the vertex it was reached from (a ramp into a body does not creep in)
MAX_VISIT = 250000         # growth stops here: "mesh too dense for a live search" (about 10 microseconds per vertex: 2.5 s)
MAX_PATCH_FRACTION = 0.7   # a patch of more than this share of the mesh is the whole body, not a limb
EPS_FRAC = 2e-4            # inward ray starts this x the mesh bounding-box diagonal under the surface
BEND_HINT = (0.0, 1.0, 0.0)   # the elbow points to the character's back; test files all face -Y (stated in FINDINGS)
BEND_OFFSET = 0.025        # of the limb length: how far the hinted elbow sits off the shoulder-wrist line
ROOT_MODE = "first_bin"    # where the root joint goes: "ring" (centroid of the junction ring), "axis_ring" (that centroid projected on the axis), "first_bin" (the first medial bin, set back half a bin)
STRAIGHT_DEG = 15.0        # below this turning angle at the elbow the limb counts as straight: the hint decides the plane


class LimbCache:
    """Per target mesh (evaluated, at drag start). Local space arrays; `M` takes local to world."""

    def __init__(self, depsgraph, obj):
        t0 = time.perf_counter()
        self.obj = obj
        self.M = obj.matrix_world.copy()
        M3 = np.array(self.M.to_3x3())
        self.scale = float(np.cbrt(abs(np.linalg.det(M3)))) or 1.0
        ev = obj.evaluated_get(depsgraph)
        me = ev.to_mesh()
        try:
            nv = len(me.vertices)
            co = np.empty(nv * 3, np.float32)
            me.vertices.foreach_get("co", co)
            self.co = co.reshape(nv, 3).astype(np.float64)
            nr = np.empty(nv * 3, np.float32)
            me.vertex_normals.foreach_get("vector", nr)
            self.nrm = nr.reshape(nv, 3).astype(np.float64)
            ne = len(me.edges)
            ed = np.empty(ne * 2, np.int32)
            me.edges.foreach_get("vertices", ed)
            ed = ed.reshape(ne, 2)
            me.calc_loop_triangles()
            nt = len(me.loop_triangles)
            tv = np.empty(nt * 3, np.int32)
            me.loop_triangles.foreach_get("vertices", tv)
            self.tri = tv.reshape(nt, 3)
            tp = np.empty(nt, np.int32)
            me.loop_triangles.foreach_get("polygon_index", tp)
            self.tri_poly = tp
        finally:
            ev.to_mesh_clear()
        self.nv = nv
        self.edges = ed
        a, b = ed[:, 0], ed[:, 1]
        src = np.concatenate([a, b])
        dst = np.concatenate([b, a])
        order = np.argsort(src, kind="stable")
        self.adj_idx = dst[order]
        self.adj_ptr = np.zeros(nv + 1, np.int64)
        np.cumsum(np.bincount(src, minlength=nv), out=self.adj_ptr[1:])
        self.elen = np.linalg.norm(self.co[a] - self.co[b], axis=1)
        diag = float(np.linalg.norm(self.co.max(axis=0) - self.co.min(axis=0)))
        self.eps = EPS_FRAC * diag
        self.bvh = BVHTree.FromObject(obj, depsgraph)
        self.T = np.full(nv, -1.0)           # thickness (local units), -1 not computed, -2 open (the inward ray missed)
        self.med = np.zeros((nv, 3))         # medial point, local
        self.casts = 0
        self.patch_cache = {}
        self.build_ms = (time.perf_counter() - t0) * 1000.0

    def thickness(self, i):
        t = self.T[i]
        if t != -1.0:
            return t
        n = self.nrm[i]
        o = self.co[i] - n * self.eps
        self.casts += 1
        hit = self.bvh.ray_cast(Vector(o), Vector(-n))
        if hit is None or hit[0] is None:
            self.T[i] = -2.0
            return -2.0
        d = hit[3] + self.eps                      # thickness measured from the surface point
        self.T[i] = d
        self.med[i] = self.co[i] - n * (d / 2.0)
        return d

    def neighbours(self, i):
        return self.adj_idx[self.adj_ptr[i]:self.adj_ptr[i + 1]]

    def face_verts(self, poly):
        sel = np.nonzero(self.tri_poly == poly)[0]
        return np.unique(self.tri[sel].ravel()) if len(sel) else np.zeros(0, np.int32)

    def to_world(self, p):
        return self.M @ Vector(p)


class _Hist:
    """Running median on a log-scale histogram (a sorted list would cost O(n) per insert)."""
    LO, RATIO, N = 1e-5, 1.04, 400

    def __init__(self):
        self.c = np.zeros(self.N, np.int64)
        self.n = 0
        self.med = 0.0

    def add(self, x):
        k = int(min(self.N - 1, max(0, math.log(max(x, self.LO) / self.LO) / math.log(self.RATIO))))
        self.c[k] += 1
        self.n += 1
        if self.n < 8 or self.n % 16 == 0:
            j = int(np.searchsorted(np.cumsum(self.c), self.n / 2.0))
            self.med = self.LO * (self.RATIO ** (j + 0.5))


def grow(cache, seed_verts, limit, jump=JUMP, step_limit=STEP_LIMIT, max_visit=MAX_VISIT):
    """Grows the patch from the seed vertices. -> dict(acc (bool array), rej (junction ring vertex ids), reason, visited, capped, median, n).
    limit: thickness limit in local units. Seed vertices that are open or above the limit make the whole find fail."""
    nv = cache.nv
    state = np.zeros(nv, np.int8)          # 0 unseen, 1 queued, 2 accepted, 3 rejected (jump), 4 rejected (open or above the limit)
    hist = _Hist()
    ok_seed = []
    for v in seed_verts:
        t = cache.thickness(v)
        state[v] = 1
        if 0 < t <= limit:
            ok_seed.append(int(v))
    if not ok_seed:
        return dict(acc=None, rej=[], reason="no limb here: the surface under the cursor is open or thicker than a limb", visited=len(seed_verts), capped=False)
    for v in ok_seed:
        hist.add(cache.T[v])
    seedset = set(ok_seed)
    queue = list(ok_seed)
    parent = {v: v for v in ok_seed}
    head, visited, capped = 0, 0, False
    while head < len(queue):
        v = queue[head]
        head += 1
        t = cache.thickness(v)
        visited += 1
        if t < 0 or t > limit:
            state[v] = 4
            continue
        if v not in seedset and (t > jump * hist.med or t > step_limit * cache.T[parent[v]]):
            state[v] = 3
            continue
        state[v] = 2
        hist.add(t)
        for w in cache.neighbours(v):
            if state[w] == 0:
                state[w] = 1
                parent[int(w)] = v
                queue.append(int(w))
        if visited >= max_visit:
            capped = True
            break
    acc = state == 2
    rej = np.nonzero((state == 3) | (state == 4))[0]
    ring = [int(v) for v in rej if acc[cache.neighbours(v)].any()]       # the rejected vertices touching the patch: the junction ring
    return dict(acc=acc, rej=ring, reason="", visited=visited, capped=capped, median=hist.med, n=int(acc.sum()))


def _components(cache, verts):
    vs = set(int(v) for v in verts)
    out = []
    while vs:
        s = vs.pop()
        comp, stack = [s], [s]
        while stack:
            v = stack.pop()
            for w in cache.neighbours(v):
                w = int(w)
                if w in vs:
                    vs.remove(w)
                    comp.append(w)
                    stack.append(w)
        out.append(np.array(comp))
    return out


def _distance(cache, acc, sources):
    """Distance over the patch edges (edge lengths, local units) from the source vertices (which may lie on the rim outside the patch)."""
    a, b = cache.edges[:, 0], cache.edges[:, 1]
    m = acc.copy()
    m[sources] = True
    sel = m[a] & m[b]
    ea, eb, el = a[sel], b[sel], cache.elen[sel]
    d = np.full(cache.nv, np.inf)
    d[sources] = 0.0
    for _ in range(5000):
        new = d.copy()
        np.minimum.at(new, eb, d[ea] + el)
        np.minimum.at(new, ea, d[eb] + el)
        if np.array_equal(new, d):
            break
        d = new
    return d


def _smooth(pts, rad):
    if len(pts) < 4:
        return pts, rad
    p2 = [pts[0]] + [(pts[i - 1] * 0.25 + pts[i] * 0.5 + pts[i + 1] * 0.25) for i in range(1, len(pts) - 1)] + [pts[-1]]
    r2 = [rad[0]] + [(rad[i - 1] * 0.25 + rad[i] * 0.5 + rad[i + 1] * 0.25) for i in range(1, len(rad) - 1)] + [rad[-1]]
    return p2, r2


def centre_line(cache, acc, ring):
    """-> dict(points (local, root first), radii (local), root_kind, junction (local points), length, n_bins) or None."""
    idx = np.nonzero(acc)[0]
    valid = idx[cache.T[idx] > 0]
    # the ends of the patch by its principal axis; the root end is the one the junction ring touches, else the thicker end
    P = cache.co[valid]
    c0 = P.mean(axis=0)
    _u, _s, vt = np.linalg.svd(P - c0, full_matrices=False)
    ax = vt[0]
    proj = (P - c0) @ ax
    lo_p, hi_p = float(proj.min()), float(proj.max())
    ext = hi_p - lo_p
    ring = np.array(ring, dtype=int)
    rp = (cache.co[ring] - c0) @ ax if len(ring) else np.zeros(0)
    ends = []
    for sign in (0, 1):
        in_end = (proj <= lo_p + 0.2 * ext) if sign == 0 else (proj >= hi_p - 0.2 * ext)
        ring_end = ring[(rp <= lo_p + 0.2 * ext) if sign == 0 else (rp >= hi_p - 0.2 * ext)] if len(ring) else ring
        ring_end = ring_end[cache.T[ring_end] > 0] if len(ring_end) else ring_end
        ends.append(dict(ring=ring_end, thick=float(cache.T[valid[in_end]].mean()) if in_end.any() else 0.0,
                         far=valid[np.argmin(proj) if sign == 0 else np.argmax(proj)]))
    has = [len(e["ring"]) >= 3 for e in ends]
    if has[0] != has[1]:
        e = ends[0] if has[0] else ends[1]
        root_kind = "body"
    elif has[0] and has[1]:
        e = max(ends, key=lambda x: x["thick"])      # both ends open into something (a hand against the thigh): the thicker end
        root_kind = "body"
    else:
        e = max(ends, key=lambda x: x["thick"])      # a floating limb: the thicker end
        root_kind = "thicker end"
    comp = e["ring"] if root_kind == "body" else np.array([e["far"]])
    d = _distance(cache, acc, comp)
    dv = d[valid]
    fin = np.isfinite(dv)
    valid, dv = valid[fin], dv[fin]
    if len(valid) < 4:
        return None
    L = float(dv.max())
    w = max(L / 50.0, 2.5 * float(np.median(cache.elen)), 1e-6)       # bin width: a few edge lengths, not below 1/50 of the length
    nb = int(L / w) + 1
    bi = np.minimum((dv / w).astype(int), nb - 1)
    pts, rad = [], []
    for k in range(nb):
        sel = valid[bi == k]
        if len(sel) < 2 and k not in (0, nb - 1):
            continue
        if len(sel) == 0:
            continue
        pts.append(cache.med[sel].mean(axis=0))
        rad.append(float(cache.T[sel].mean() / 2.0))
    if len(pts) < 3:
        return None
    pts, rad = _smooth(pts, rad)
    p0 = np.array(pts[0])
    k = min(3, len(pts) - 1)
    ax = np.array(pts[k]) - p0
    ax = ax / max(np.linalg.norm(ax), 1e-12)
    if root_kind != "body":
        root = p0
    elif ROOT_MODE == "ring":
        root = cache.co[comp].mean(axis=0)
    elif ROOT_MODE == "axis_ring":
        root = p0 + ax * float((cache.co[comp].mean(axis=0) - p0) @ ax)
    else:
        root = p0 - ax * (0.5 * w)
    return dict(points=[np.array(root)] + [np.array(p) for p in pts], radii=[rad[0]] + rad, root_kind=root_kind,
                junction=cache.co[comp], length=L, n_bins=len(pts))


def object_hint(matrix_world):
    """review patch: BEND_HINT is the back of a character whose own frame faces -Y; turned with the object, so a character rotated
    in the scene still bends its elbow backward (world +Y bent it forward on a body turned 180 degrees)."""
    return (matrix_world.to_3x3().normalized() @ Vector(BEND_HINT)).normalized()


def apply_bend_hint(joints, elbows, hint=BEND_HINT):
    """For the IK arm (one elbow): when the limb is nearly straight the elbow is placed off the shoulder-wrist line toward the
    character's back so the IK bends the right way. Real bends (above STRAIGHT_DEG) are kept. -> (joints, hinted)."""
    if elbows != 1 or len(joints) < 3:
        return joints, False
    (n0, sh, s0), (n1, el, s1), (n2, wr, s2) = joints[0], joints[1], joints[2]
    d1, d2 = el - sh, wr - el
    if d1.length < 1e-9 or d2.length < 1e-9:
        return joints, False
    if math.degrees(d1.angle(d2)) >= STRAIGHT_DEG:
        return joints, False
    axis = (wr - sh).normalized()
    h = Vector(hint)
    perp = h - axis * h.dot(axis)
    if perp.length < 0.35:                       # the limb points along the hint (an arm held forward or back): bend downward
        dn = Vector((0, 0, -1))
        perp = dn - axis * dn.dot(axis)
    perp.normalize()
    L = d1.length + d2.length
    el2 = sh + axis * d1.dot(axis) + perp * (BEND_OFFSET * L)
    return [(n0, sh, s0), (n1, el2, s1), (n2, wr, s2)] + list(joints[3:]), True


def find_limb(cache, seed_poly, seed_point, part="arm", flip=False, max_radius=0.12, spec=None, hand_frac=None, elbow_frac=None, bend_hint=True):
    """The limb patch under the cursor. seed_poly: polygon index of the cursor ray's first hit on cache.obj; seed_point: world hit point.
    -> dict in the shape tube.find_tube returns (ok, reason, points, radii, joints, arc, obj, length, root_end, c0, ms, casts, bends), plus
       `acc` (patch vertex mask) and `junction` (world points) for the preview."""
    t0 = time.perf_counter()
    spec = spec or tube.SPECS[part]
    com = dict(tube.COMMON)
    out = dict(ok=False, reason="", part=part, casts=0, ms=0.0, points=[], radii=[], joints=[], bends=[], obj=cache.obj, c0=Vector(seed_point), r0=0.0,
               root_end="", tip_end="", length=0.0, flipped=bool(flip), finder="limb", patch_verts=0, seed_t=None)
    n0 = cache.casts
    sv = cache.face_verts(seed_poly)
    if len(sv) == 0:
        out["reason"] = "the cursor is not on a face"
        return _fin(out, cache, n0, t0)
    limit = 2.0 * max_radius / cache.scale
    key = round(limit, 6)
    hit = cache.patch_cache.get(key)
    if hit is None or not hit["acc"][sv].all():          # a seed face inside the patch grown last reuses it: moving along a limb costs nothing
        g = grow(cache, sv, limit)
        out["visited"] = g["visited"]
        if g["acc"] is None:
            out["reason"] = g["reason"]
            return _fin(out, cache, n0, t0)
        if g["capped"]:
            out["reason"] = "mesh too dense for a live search (%d vertices visited)" % g["visited"]
            return _fin(out, cache, n0, t0)
        if g["n"] > MAX_PATCH_FRACTION * cache.nv:
            out["reason"] = "no limb here: the patch grew over the whole mesh"
            return _fin(out, cache, n0, t0)
        hit = dict(acc=g["acc"], cl=centre_line(cache, g["acc"], g["rej"]), n=g["n"], median=g["median"])
        cache.patch_cache = {key: hit}
    out["patch_verts"] = hit["n"]
    out["acc"] = hit["acc"]
    cl = hit["cl"]
    if cl is None:
        out["reason"] = "no limb found (patch of %d vertices has no centre line)" % hit["n"]
        return _fin(out, cache, n0, t0)
    s = cache.scale
    pts = [cache.to_world(p) for p in cl["points"]]
    rad = [r * s for r in cl["radii"]]
    if flip:
        pts, rad = pts[::-1], rad[::-1]
    arc = tube._arc(pts)
    L = arc[-1]
    out["points"], out["radii"] = pts, rad
    if L < com["min_length"]:
        out["reason"] = "no limb found (%.0f cm long)" % (L * 100)
        return _fin(out, cache, n0, t0)
    if L > com["max_length"]:
        out["reason"] = "too long for a limb (%.0f cm)" % (L * 100)
        return _fin(out, cache, n0, t0)
    plan, bends = tube.plan_joints(pts, arc, rad, spec, hand_frac if hand_frac is not None else com["hand_frac"],
                                   elbow_frac if elbow_frac is not None else com["elbow_frac"])
    joints = [(n, tube.point_at(pts, arc, sv_), sv_) for n, sv_ in plan]
    hinted = False
    if bend_hint:
        joints, hinted = apply_bend_hint(joints, spec["elbows"], hint=object_hint(cache.M))      # review patch: the object's frame
    out.update(ok=True, arc=arc, length=L, bends=bends, joints=joints, hinted=hinted, root_end=("flipped" if flip else cl["root_kind"]),
               tip_end="-", inside_volume=cl["root_kind"] == "body", junction=[cache.to_world(p) for p in cl["junction"]], r0=float(np.median(rad)))
    return _fin(out, cache, n0, t0)


def _fin(out, cache, n0, t0):
    out["casts"] = cache.casts - n0
    out["ms"] = (time.perf_counter() - t0) * 1000.0
    return out


def patch_triangles(cache, acc):
    """World-space triangles of the patch (all three corners inside): array Nx3x3, pushed 1.5 mm along the normals so they lie over the surface."""
    tv = cache.tri[acc[cache.tri].all(axis=1)]
    if len(tv) == 0:
        return np.zeros((0, 3, 3))
    M = np.array(cache.M)
    co = cache.co[tv] + cache.nrm[tv] * (0.0015 / cache.scale)
    return co @ M[:3, :3].T + M[:3, 3]
