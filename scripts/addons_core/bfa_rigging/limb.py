# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
View-independent limb finder: it measures the mesh, not the view.

For a surface vertex the ray from just under the surface along the inverted normal hits the opposite side: its length is
the local thickness, its midpoint a medial point (a point on the limb's axis). A limb is a connected patch of the
surface whose thickness stays similar; the body is where the thickness jumps. The cursor only picks the starting
face. Steps:
  1. LimbCache (once per target mesh): vertex positions, normals, adjacency, a BVH tree of the evaluated mesh.
     The inward rays go to this tree only (other objects never count). Thickness and medial point are computed
     lazily, only for the vertices the growth visits.
  2. grow(): breadth-first growth over the mesh edges from the seed face. A vertex joins while its thickness stays
     below JUMP x the running median of the patch and below a local step limit against the vertex it was reached
     from. Vertices that fail are the junction ring (the root side). Thin parts (fingers) stay in: only an upper
     limit exists.
  3. centre_line(): distance of every patch vertex from the junction ring (edge lengths, vectorised Bellman-Ford),
     binned; the medial points of a bin are averaged, the radii too; lightly smoothed. Root at the junction, tip at
     the far end. Without a junction (a floating limb) the ends come from the principal axis and the thicker end
     is the root.
  4. joints: tube.plan_joints (bends above 15 degrees first, else the limb's proportions), then the bend hint for the
     IK arm.
find_trunk reads the trunk (spine asset) the same way, with limits of its own.
Pure functions and a cache class, no UI, no GPU. World space at the interface, local space inside.
"""
import heapq
import math
import time
import numpy as np
from bpy.app.translations import pgettext_n as n_, pgettext_rpt as rpt_
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import tube
from . import proxy as P

# a vertex thicker than this x the running median of the patch is the body
JUMP = 1.8
# ... or thicker than this x the vertex it was reached from (a ramp into a body does not creep in)
STEP_LIMIT = 1.5
# growth stops here: "mesh too dense for a live search" (about 10 microseconds per vertex: 2.5 s)
MAX_VISIT = 250000
# a patch of more than this share of the mesh is the whole body, not a limb
MAX_PATCH_FRACTION = 0.7
EPS_FRAC = 2e-4            # inward ray starts this x the mesh bounding-box diagonal under the surface
BEND_HINT = (0.0, 1.0, 0.0)   # the elbow points to the back of a character that faces -Y
BEND_OFFSET = 0.025        # of the limb length: how far the hinted elbow sits off the shoulder-wrist line
# the data's vertices come first in the evaluated mesh, in order
KEEPS_VERTEX_ORDER = {'SUBSURF', 'MULTIRES', 'ARMATURE'}
# below this turning angle at the elbow the limb counts as straight: the hint decides the plane
STRAIGHT_DEG = 15.0
# One mesh object may hold several bodies: each then has its own size. Pieces (connected parts of the surface) are one
# body when their surfaces come this close (x the larger piece's size: eyes, clothes) ...
SAME_BODY_GAP = 0.02
# ... or their middles stand on one upright axis, horizontally this close (x the larger size: a cape that hangs free,
# the two legs of a jointed figure)
SAME_BODY_AXIS = 0.15
# a piece thinner than this x its size is no body and joins none: a floor, a staff, a shield, a hair card
BODY_MIN_DEPTH = 0.08
# a body among several is at least this tall against the tallest one (a child beside an adult; no prop)
BODY_MIN_HEIGHT = 0.45
# A limb on its own (the arms of a jointed figure in one object) is no body: a tube, at least this many times longer
# than thick, both measured along the surface so that a bent one counts the same ...
LIMB_MIN_SLENDER = 3.5
# (one of two pieces, a forearm after its upper arm, may be this stout; a torso is stouter)
LIMB_MIN_SLENDER_PART = 3.0
# ... with no more than this share of its vertices on side branches (fingers, a heel). A body as slender has its other
# leg and its arms there
LIMB_MAX_BRANCHED = 0.1
# beside a body with branches, a tube this long against it is no limb of a body but a thing of its own (a column, a
# staff), and stays what it was taken for: a second body, the first then measured by itself
LIMB_MAX_OF_BODY = 0.65
# the proxy of a mesh with several bodies gets the vertices of one body for each, up to this many
MAX_PROXY_BODIES = 4

# A thing welded into the hand (a stick, a staff, a sword) is thinner than the arm, so the growth runs on into it and
# the centre line ends at its end, or nowhere sensible. It is told from a limb by its surface: a straight bar of one
# thickness, its vertices' medial points on one line ...
PROP_EVEN = 0.05             # ... the thickness the same within this share (and PROP_NOISE) ...
PROP_NOISE = 0.004           # (metres of a 1.8 m human: a remesh leaves a thin bar uneven)
PROP_STRAIGHT = 0.4          # ... off the line by no more than this x the radius (and half of PROP_NOISE) ...
PROP_THIN = 0.6              # ... much thinner than the limb at its thickest (a tube or block arm is one bar all along)
PROP_LENGTH = 0.15           # ... and this long at the least (metres of a 1.8 m human; fingers are shorter)
PROP_RADII = 6.0             # ... and this many radii
PROP_GAP = 0.1               # a bar has no hole in it longer than this, the hand round it (metres of a 1.8 m human)
PROP_HAND = 0.08             # what lies this near beside the bar is the hand that holds it (metres of a 1.8 m human)
PROP_TRIES = 300             # lines tried; the same ones every time
PROP_FREE = 0.1              # ... and this much of it at the least sticks out of the hand (metres of a 1.8 m human)
# a read that was accepted with the bar in it is replaced only by an arm of at least this share of the expected length,
# so that the thin end of an unusual arm (a robot's rod and claw) is not cut off
PROP_KEEP = 0.9


def _size_of(ext):
    """the finder's limits are metres of a 1.8 m human; a body scaled 1.3 or 0.5 gets them scaled (a dead zone of
    15 % leaves ordinary bodies alone). The bounds are wide, so that a body scaled 0.1 or 10 still has limbs"""
    return 1.0 if 0.85 <= ext / 1.8 <= 1.15 else min(50.0, max(0.02, ext / 1.8))


def _pieces(nv, edges):
    """for every vertex the number (0, 1, ...) of the connected piece it belongs to"""
    label = np.arange(nv)
    a = np.concatenate([edges[:, 0], edges[:, 1]])
    b = np.concatenate([edges[:, 1], edges[:, 0]])
    while True:
        la, lb = label[a], label[b]
        if np.array_equal(la, lb):
            break
        np.minimum.at(label, np.maximum(la, lb), np.minimum(la, lb))
        # pointer jumping: the passes do not grow with the length of a piece
        while not np.array_equal(label, label[label]):
            label = label[label]
    return np.unique(label, return_inverse=True)[1]


def _edges_of(tri):
    e = np.sort(np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), axis=1)
    return np.unique(e, axis=0)


def _near(a, b, gap):
    """True when a point of `a` and one of `b` are in the same or in neighbouring cells of size `gap`"""
    lo = np.minimum(a.min(axis=0), b.min(axis=0))
    ca, cb = ((a - lo) / gap).astype(np.int64) + 1, ((b - lo) / gap).astype(np.int64) + 1
    n = np.maximum(ca.max(axis=0), cb.max(axis=0)) + 2
    step = np.array((n[1] * n[2], n[2], 1))
    ka, kb = np.unique(ca @ step), cb @ step
    around = np.array([(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1)]) @ step
    return bool(np.isin((kb[:, None] + around).ravel(), ka).any())


def _shape(co, edges):
    """
    (slenderness, branched share) of one connected piece, its edges numbered within it: the length along the surface from
    one tip against the thickness of the slices cut at equal distances from it, and the share of the vertices that lie
    beside the largest part of their slice
    """
    n = len(co)
    length = np.linalg.norm(co[edges[:, 0]] - co[edges[:, 1]], axis=1)
    adj = [[] for _ in range(n)]
    for (a, b), d in zip(edges.tolist(), length.tolist()):
        adj[a].append((b, d))
        adj[b].append((a, d))
    # from the point farthest from the middle: the tip of a limb
    end = int(((co - co.mean(axis=0)) ** 2).sum(axis=1).argmax())
    start = [np.inf] * n
    start[end] = 0.0
    todo = [(0.0, end)]
    while todo:
        d, v = heapq.heappop(todo)
        if d > start[v]:
            continue
        for w, step in adj[v]:
            if d + step < start[w]:
                start[w] = d + step
                heapq.heappush(todo, (d + step, w))
    start = np.array(start)
    long = float(start.max())
    # a slice narrower than two edges would fall apart by itself
    width = max(long / 20, 2.0 * float(np.median(length)), 1e-12)
    level = (start / width).astype(np.int64)
    part = _pieces(n, edges[level[edges[:, 0]] == level[edges[:, 1]]])
    size = np.bincount(part)
    at = np.zeros(len(size), np.int64)
    at[part] = level
    largest = np.zeros(int(level.max()) + 1, np.int64)
    np.maximum.at(largest, at, size)
    middle = np.stack([np.bincount(part, co[:, k]) for k in range(3)], axis=1) / size[:, None]
    radius = np.bincount(part, np.linalg.norm(co - middle[part], axis=1)) / size
    thick = 2.0 * float(np.median(radius[part]))
    return long / max(thick, 1e-12), 1.0 - float(largest.sum()) / n


def _has_legs(g, lows, highs, size):
    """
    True for a jointed figure, each piece of which may well be a tube: two long pieces of the group stand side by side,
    as legs do, and it has a third (a torso). The pieces of one limb follow each other, a sleeve lies around its arm
    """
    large = g[size[g] >= 0.3 * size[g].max()]
    if len(large) < 3:
        return False
    for n, i in enumerate(large):
        for j in large[n + 1:]:
            along = np.argmax(highs[i] - lows[i])
            both = np.minimum(highs[i], highs[j]) - np.maximum(lows[i], lows[j])
            if both[along] >= 0.5 * max(size[i], size[j]) and both.min() < 0.0:
                return True
    return False


def _without_limbs(groups, co, edges, verts, lows, highs, size):
    """
    The groups of pieces (`verts`: the vertices of each piece; `lows`, `highs`: its box) that are no limbs on their own:
    a group is one when all its large pieces are, and no two of them are legs
    """
    limbs, longest, body = [], [], 0.0
    for g in groups:
        longest.append(size[g].max())
        if _has_legs(g, lows, highs, size):
            limbs.append(False)
            body = max(body, (highs[g].max(axis=0) - lows[g].min(axis=0)).max())
            continue
        shapes = []
        for i in g[size[g] >= 0.5 * longest[-1]]:
            v = np.sort(verts[i])
            shapes.append(_shape(co[v], np.searchsorted(v, edges[np.isin(edges[:, 0], v)])))
        slender, branched = zip(*shapes)
        limbs.append(max(slender) >= LIMB_MIN_SLENDER and min(slender) >= LIMB_MIN_SLENDER_PART
                     and max(branched) <= LIMB_MAX_BRANCHED)
        if max(branched) > LIMB_MAX_BRANCHED:
            body = max(body, longest[-1])
    limbs = [limb and (body == 0.0 or long < LIMB_MAX_OF_BODY * body) for limb, long in zip(limbs, longest)]
    # what is short against the limbs beside it belongs to them: the loose hands of two arms
    least = BODY_MIN_HEIGHT * max((long for limb, long in zip(limbs, longest) if limb), default=0.0)
    return [g for g, limb, long in zip(groups, limbs, longest) if not limb and long >= least]


def _bodies(co, world, edges):
    """
    The bodies of a surface that clearly holds several, -> (for every vertex the index of its body, or of the body
    nearest to its piece; the vertex mask of each body without what is only near it). None for one body, with whatever
    loose parts: the whole mesh is measured then. `co` are the local places (sizes), `world` the same points turned as
    the object is (up is Z).
    """
    of = _pieces(len(co), edges)
    count = int(of.max()) + 1
    if count < 2:
        return None
    order = np.argsort(of, kind="stable")
    start = np.searchsorted(of[order], np.arange(count))
    lows, highs = np.minimum.reduceat(co[order], start), np.maximum.reduceat(co[order], start)
    wlo, whi = np.minimum.reduceat(world[order], start), np.maximum.reduceat(world[order], start)
    dims = np.sort(highs - lows, axis=1)
    size = dims[:, 2]
    solid = np.nonzero((dims[:, 0] >= BODY_MIN_DEPTH * size) & (size > 0.0))[0]
    if len(solid) < 2:
        return None
    mid = (wlo + whi)[:, :2] / 2
    group = np.arange(count)
    verts = np.split(order, start[1:])
    # largest first: most small parts then join a body by one look at their boxes
    solid = solid[np.argsort(-size[solid])]
    for k, i in enumerate(solid):
        rest = solid[k + 1:]
        big = size[i]          # the larger of each pair: they come sorted
        gap = SAME_BODY_GAP * big
        # asked of all the later pieces at once: a mesh may have hundreds
        axis = np.linalg.norm(mid[rest] - mid[i], axis=1) <= SAME_BODY_AXIS * big
        meet = np.all((wlo[i] <= whi[rest] + gap) & (wlo[rest] <= whi[i] + gap), axis=1)
        for j, same in zip(rest[axis | meet], axis[axis | meet]):
            if group[i] == group[j]:
                continue
            if not same:
                # only the vertices where the two boxes meet can be near each other
                lo, hi = np.maximum(wlo[i], wlo[j]) - gap, np.minimum(whi[i], whi[j]) + gap
                a, b = (world[verts[x]] for x in (i, j))
                a = a[np.all((a >= lo) & (a <= hi), axis=1)]
                b = b[np.all((b >= lo) & (b <= hi), axis=1)]
                same = len(a) > 0 and len(b) > 0 and _near(a, b, gap)
            if same:
                group[group == group[j]] = group[i]
    groups = [solid[group[solid] == g] for g in np.unique(group[solid])]
    tall = np.array([whi[g, 2].max() - wlo[g, 2].min() for g in groups])
    bodies = [g for g, t in zip(groups, tall) if t >= BODY_MIN_HEIGHT * tall.max()]
    # the pieces of a figure with gaps at its joints meet nowhere, and a thigh alone is too short to reach the torso's
    # axis: asked again of what they have become, the whole legs and the torso
    n = 0
    while n < len(bodies):
        lo, hi = wlo[bodies[n]].min(axis=0), whi[bodies[n]].max(axis=0)
        for k in range(n + 1, len(bodies)):
            lo2, hi2 = wlo[bodies[k]].min(axis=0), whi[bodies[k]].max(axis=0)
            reach = SAME_BODY_AXIS * max((hi - lo).max(), (hi2 - lo2).max())
            if np.linalg.norm((lo + hi - lo2 - hi2)[:2] / 2) <= reach:
                bodies[n] = np.concatenate([bodies[n], bodies.pop(k)])
                n = -1          # it may reach another one now
                break
        n += 1
    # asked last and only of an object that would hold several: what is a limb and no more is not one of them
    if len(bodies) > 1:
        bodies = _without_limbs(bodies, co, edges, verts, lows, highs, size)
    if len(bodies) < 2:
        return None
    box = [(lows[g].min(axis=0), highs[g].max(axis=0)) for g in bodies]
    # every piece, a body's or not (a prop, a hair card), is read with the body whose box its middle is nearest to
    middles = (lows + highs) / 2
    far = np.array([np.linalg.norm(np.maximum(0.0, np.maximum(lo - middles, middles - hi)), axis=1) for lo, hi in box])
    body_of_piece = far.argmin(axis=0)
    for n, g in enumerate(bodies):
        body_of_piece[g] = n
    return body_of_piece[of], [np.isin(of, g) for g in bodies]


def _clean_bodies(me, turn, shells):
    """the vertices of the largest body when every shell of the mesh data looks like a body of its own (two or more
    clean bodies in one object) with its faces turned outwards, else 0. `turn` takes its places to the sizes and the up
    axis _bodies asks for"""
    co, tri = P.read_mesh_arrays(me)
    ed = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get("vertices", ed)
    found = _bodies(co, co @ turn.T, ed.reshape(-1, 2))
    if found is None or len(found[1]) != shells:
        return 0
    # a body turned inside out (one mirrored by a negative scale, then joined) has its inward rays leave it; a proxy
    # does not care. The volume a closed surface encloses is negative then
    volume = np.einsum("ij,ij->i", co[tri[:, 0]], np.cross(co[tri[:, 1]], co[tri[:, 2]]))
    if any(volume[m[tri[:, 0]]].sum() <= 0.0 for m in found[1]):
        return 0
    return max(int(m.sum()) for m in found[1])


class LimbCache:
    """
    Per target mesh (evaluated, made at the first search). Local space arrays; `M` takes local to world.
    The arrays are those of a PROXY (proxy.py) when the mesh is dense (a body above proxy.PROXY_MIN_VERTS) or messy
    (open edges, or shells that are not each a clean body of its own), or when proxy="always"; with proxy="never" they
    are those of the mesh itself. With a proxy the cursor's hit point is mapped to the nearest proxy face (nearest_face)
    and everything else is the same code.
    """

    def __init__(self, depsgraph, obj, proxy="auto"):
        t0 = time.perf_counter()
        self.obj = obj
        self.M = obj.matrix_world.copy()
        M3 = np.array(self.M.to_3x3())
        self.scale = float(np.cbrt(abs(np.linalg.det(M3)))) or 1.0
        ev = obj.evaluated_get(depsgraph)
        me = ev.to_mesh()
        self.health = None
        try:
            self.real_nv = len(me.vertices)
            if not self.real_nv:
                raise RuntimeError(rpt_("the mesh has no vertices: there is nothing to measure"))
            # dense is said of one body: several clean ones may hold more vertices together
            use = proxy == "always" or (proxy == "auto" and self.real_nv > P.PROXY_MIN_VERTS * MAX_PROXY_BODIES)
            clean = 0          # the number of bodies, where each seems to be a clean one
            if proxy == "auto" and not use:
                self.health = P.mesh_health(me)             # (edges not shared by two faces, shells)
                # several clean bodies are not a messy mesh: each is read as it is alone. Through a proxy the fingers,
                # thinner than its voxels, fall out of the arm's patch and the bind leaves them behind
                open_edges, shells = self.health
                largest = _clean_bodies(me, M3 / self.scale, shells) if not open_edges and shells > 1 else 0
                use = (open_edges > 0 or (shells > 1 and not largest)
                       or (largest or self.real_nv) > P.PROXY_MIN_VERTS)
                clean = shells if largest and not use else 0
            # The vertices of a mesh are not spread evenly: cut off arms look like bodies there, for the many vertices
            # of their fingers. The even surface of a proxy tells, so one is made for several clean bodies too
            self.is_proxy = bool(use or clean)
            if not use:
                nv = self.real_nv
                co = np.empty(nv * 3, np.float32)
                me.vertices.foreach_get("co", co)
                co = co.reshape(nv, 3).astype(np.float64)
                nr = np.empty(nv * 3, np.float32)
                me.vertex_normals.foreach_get("vector", nr)
                nrm = nr.reshape(nv, 3).astype(np.float64)
                ne = len(me.edges)
                ed = np.empty(ne * 2, np.int32)
                me.edges.foreach_get("vertices", ed)
                ed = ed.reshape(ne, 2)
                me.calc_loop_triangles()
                nt = len(me.loop_triangles)
                tv = np.empty(nt * 3, np.int32)
                me.loop_triangles.foreach_get("vertices", tv)
                tp = np.empty(nt, np.int32)
                me.loop_triangles.foreach_get("polygon_index", tp)
                tri = tv.reshape(nt, 3)
                real = co, nrm, tri, tp, ed
        finally:
            ev.to_mesh_clear()
        self.proxy_info = None
        if self.is_proxy:
            real_bvh = BVHTree.FromObject(obj, depsgraph)
            try:
                pr = P.build(depsgraph, obj, real_bvh=real_bvh)
            except Exception as ex:
                # callers report a RuntimeError of one line as it is (restore.plain_error), without a traceback
                raise RuntimeError(rpt_("the mesh could not be measured: remeshing it failed. "
                                        "Apply its modifiers or clean it up, then try again")) from ex
            co, tri = pr["co"], pr["tris"]
            if not len(co) or not len(tri):
                # the voxel remesh of a thin open sheet (a wing, a cape) can leave nothing: measure the mesh itself then
                self.__init__(depsgraph, obj, proxy="never")
                return
            found = _bodies(co, co @ (M3 / self.scale).T, _edges_of(tri))
            if found is not None:
                # the proxy's vertices are counted for one body: shared out, each would be measured coarser than alone
                target = P.TARGET_VERTS * min(len(found[1]), MAX_PROXY_BODIES)
                finer = P.build(depsgraph, obj, real_bvh=real_bvh, target=target)
                # the remesh of a thin open sheet (a box arm without ends) can leave nothing at this voxel size
                found = (_bodies(finer["co"], finer["co"] @ (M3 / self.scale).T, _edges_of(finer["tris"]))
                         if len(finer["tris"]) else None)
                # looked at closer, thin parts may show that these are limbs: the mesh is then measured as any other
                if found is not None:
                    pr = finer
                    co, tri = pr["co"], pr["tris"]
            nt = len(tri)
            # every proxy triangle is its own "polygon": nearest_face gives a face index
            tp = np.arange(nt, dtype=np.int32)
            nrm = _vertex_normals(co, tri)
            ed = _edges_of(tri)
            self.proxy_info = dict(verts=len(co), tris=nt, voxel=pr["voxel"], ms=pr["ms"], ms_remesh=pr["ms_remesh"],
                                   ms_snap=pr["ms_snap"], snapped=pr["snapped"],
                                   real_verts=self.real_nv, health=self.health)
            if clean and found is not None and len(found[1]) == clean:
                self.is_proxy, self.proxy_info = False, None
                co, nrm, tri, tp, ed = real
        self.co, self.nrm, self.tri, self.tri_poly, self.edges = co, nrm, tri, tp, ed
        nv = len(co)
        self.co, self.nrm = co, nrm
        self.nv = nv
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
        if self.is_proxy:
            self.bvh = BVHTree.FromPolygons(self.co.tolist(), self.tri.tolist(), all_triangles=True)
        else:
            self.bvh = BVHTree.FromObject(obj, depsgraph)
        # thickness (local units), -1 not computed, -2 open (the inward ray missed); filled by sync()
        self.T = np.full(nv, -1.0)
        self.Tl = [-1.0] * nv
        self._pending, self._ol, self._dl, self._adj = [], None, None, None
        self.med = np.zeros((nv, 3))         # medial point, local
        self.casts = 0
        self.patch_cache = {}
        self.prop_cache = None               # (size, patch, _prop's answer) of the last arm looked at
        self._nn = None
        ext = float((self.co.max(axis=0) - self.co.min(axis=0)).max()) * self.scale
        # the size of the target and its midline x (local; legs stay on their side of it), of the whole mesh. Where it
        # holds several bodies each has its own: ask body_at, not these two
        self.size_scale = _size_of(ext)
        self.xmid = float(np.median(self.co[:, 0]))
        self.body_of, self.bodies = None, ()
        self.spread = [(nv, float(np.median(self.elen)))]
        if not self.is_proxy:           # a proxy was asked above
            found = _bodies(self.co, self.co @ (M3 / self.scale).T, self.edges)
        if found is not None:
            self.body_of, masks = found
            self.bodies = [(_size_of(float(np.ptp(self.co[m], axis=0).max()) * self.scale),
                            float(np.median(self.co[m, 0]))) for m in masks]
            if clean and not self.is_proxy:
                # each body is measured as it is alone: not by the vertices of all, the edges of another, nor by how far
                # apart they stand
                self.spread = [(int(m.sum()), float(np.median(self.elen[m[a]]))) for m in masks]
                self.eps = EPS_FRAC * max(float(np.linalg.norm(np.ptp(self.co[m], axis=0))) for m in masks)
        # made with some work and good until the mesh changes: kept from one drag to the next
        self.kept = self.is_proxy or clean > 0
        self.bind_proxy = None         # the proxy a dense mesh of several bodies is bound from (drop.prepare_build)
        if self.is_proxy:
            self.precompute()
        self.build_ms = (time.perf_counter() - t0) * 1000.0

    def body_at(self, world_point=None, vert=None):
        """(size_scale, midline x) of the body a vertex of this cache belongs to, or the one nearest a world point"""
        if not self.bodies:
            return self.size_scale, self.xmid
        return self.bodies[self.body_index(world_point) if vert is None else self.body_of[vert]]

    def spread_at(self, vert):
        """(number of vertices, median edge length) of the surface a patch around a vertex is a part of: its body's"""
        return self.spread[0 if len(self.spread) == 1 else self.body_of[vert]]

    def body_index(self, world_point):
        """which of the mesh's several bodies (index into `bodies`) is nearest a world point"""
        d = self.co - np.array(self.M.inverted() @ Vector(world_point))
        return self.body_of[np.einsum("ij,ij->i", d, d).argmin()]

    def middle_x(self, world_point):
        """the local x with as much surface of the body nearest a world point on either side of it"""
        if self.is_proxy:
            # its vertices are spread evenly, and what the remesh leaves of an open mesh may be scraps of any area
            return self.body_at(world_point)[1]
        tri = self.tri
        if self.bodies:
            tri = tri[self.body_of[tri[:, 0]] == self.body_index(world_point)]
        a, b, c = (self.co[tri[:, k]] for k in range(3))
        x = (a[:, 0] + b[:, 0] + c[:, 0]) / 3.0
        order = np.argsort(x)
        area = np.cumsum(np.linalg.norm(np.cross(b - a, c - a), axis=1)[order])
        return float(x[order[min(np.searchsorted(area, area[-1] / 2.0), len(x) - 1)]])

    def points_at(self, world_point):
        """the world places of the surface points of the body nearest a world point; None where the mesh is one body"""
        if not self.bodies:
            return None
        d = self.co - np.array(self.M.inverted() @ Vector(world_point))
        M = np.array(self.M)
        return self.co[self.body_of == self.body_of[np.einsum("ij,ij->i", d, d).argmin()]] @ M[:3, :3].T + M[:3, 3]

    def nearest_face(self, world_point):
        """face (triangle) index of the proxy nearest to a world point; None when the tree is empty"""
        hit = self.bvh.find_nearest(self.M.inverted() @ Vector(world_point))
        return None if hit[0] is None else int(hit[2])

    def seed_near(self, world_point):
        """
        (face index, world location) of the surface point nearest to a world point: the seed for a limb dropped on a
        socket (the cursor ray hits the trunk in front of the socket, the limb grows from the one that starts at it).
        The face index is a proxy triangle with a proxy, else a polygon of the real mesh (what find_limb takes as
        seed_poly).
        """
        loc, _n, idx, _d = self.bvh.find_nearest(self.M.inverted() @ Vector(world_point))
        if loc is None:
            return None, None
        return int(idx), self.M @ Vector(loc)

    def real_to_proxy(self, depsgraph):
        """
        For every vertex of the mesh DATA (the one the weights are written to) the index of the nearest vertex of this
        cache (the proxy's, or the evaluated mesh's), int array, cached.
        """
        # Counted on the data, not on the evaluated mesh: with a Subdivision Surface or Multires modifier that has far
        # more vertices, and a mask of that length does not fit the vertex groups
        n_data = len(self.obj.data.vertices)
        if self._nn is not None and len(self._nn) == n_data:
            return self._nn
        if not self.is_proxy and self.real_nv == n_data:
            self._nn = np.arange(n_data)
            return self._nn
        t0 = time.perf_counter()
        ordered = (self.real_nv > n_data
                   and all(m.type in KEEPS_VERTEX_ORDER for m in self.obj.modifiers if m.show_viewport))
        if not self.is_proxy and ordered:          # this cache IS the evaluated mesh, its first vertices are the data's
            self._nn = np.arange(n_data)
            return self._nn
        from mathutils.kdtree import KDTree
        kd = KDTree(self.nv)
        for i, p in enumerate(self.co.tolist()):
            kd.insert(p, i)
        kd.balance()
        ev = self.obj.evaluated_get(depsgraph)
        me = ev.to_mesh()
        try:
            n = len(me.vertices)
            c = np.empty(n * 3, np.float32)
            me.vertices.foreach_get("co", c)
        finally:
            ev.to_mesh_clear()
        if n == n_data:
            cl = c.reshape(n, 3).tolist()          # the same vertices, moved (a pose, a shape key): where they are now
        elif ordered:
            cl = c.reshape(n, 3)[:n_data].tolist()
        # vertices added or removed in no known order: where the data's vertices are
        else:
            c = np.empty(n_data * 3, np.float32)
            self.obj.data.vertices.foreach_get("co", c)
            cl = c.reshape(n_data, 3).tolist()
        find = kd.find
        self._nn = np.fromiter((find(q)[1] for q in cl), dtype=np.int64, count=n_data)
        self.nn_ms = (time.perf_counter() - t0) * 1000.0
        return self._nn

    def real_region(self, depsgraph, acc):
        """
        bool mask over the vertices of the mesh data: True where the matching vertex of this cache belongs to the
        patch `acc`.
        """
        if not self.is_proxy and len(acc) == len(self.obj.data.vertices):
            return acc
        # also without a proxy, when modifiers change the vertex count
        return acc[self.real_to_proxy(depsgraph)]

    def reset(self):
        """forget every thickness (tests use it to time a cold search)"""
        self.T[:] = -1.0
        self.Tl = [-1.0] * self.nv
        self._pending = []
        self.patch_cache = {}
        if self.is_proxy:
            # a proxy always carries its thicknesses: they are part of the cache, not of a search
            self.precompute()

    def precompute(self):
        """
        thickness of every proxy vertex (about 3.5 microseconds each): spent once, when the cache is made, so a
        search is the growth only
        """
        th = self.thickness
        for i in range(self.nv):
            th(i)
        self.sync()

    def _lists(self):
        if self._ol is None:
            # ray origins and directions as plain lists: no Vector made per ray
            self._ol = (self.co - self.nrm * self.eps).tolist()
            self._dl = (-self.nrm).tolist()

    def adj_list(self):
        if self._adj is None:
            self._adj = [a.tolist() for a in np.split(self.adj_idx, self.adj_ptr[1:-1])]
        return self._adj

    def thickness(self, i):
        """
        thickness at vertex i (local units): -2 when the inward ray misses; the result is kept in the list Tl (Python
        speed in the growth loop) and written to the numpy arrays T and med by sync()
        """
        t = self.Tl[i]
        if t != -1.0:
            return t
        if self._ol is None:
            self._lists()
        self.casts += 1
        hit = self.bvh.ray_cast(self._ol[i], self._dl[i])
        if hit is None or hit[0] is None:
            t = -2.0
        else:
            t = hit[3] + self.eps                  # thickness measured from the surface point
        self.Tl[i] = t
        self._pending.append(i)
        return t

    def sync(self):
        """
        copy the thicknesses computed since the last sync into T and med (numpy, read by centre_line and
        the checks)
        """
        if not self._pending:
            return
        idx = np.array(self._pending, dtype=np.int64)
        tl = np.array([self.Tl[i] for i in self._pending])
        self.T[idx] = tl
        ok = tl > 0
        self.med[idx[ok]] = self.co[idx[ok]] - self.nrm[idx[ok]] * (tl[ok] / 2.0)[:, None]
        self._pending = []

    def neighbours(self, i):
        return self.adj_idx[self.adj_ptr[i]:self.adj_ptr[i + 1]]

    def face_verts(self, poly):
        sel = np.nonzero(self.tri_poly == poly)[0]
        return np.unique(self.tri[sel].ravel()) if len(sel) else np.zeros(0, np.int32)

    def to_world(self, p):
        return self.M @ Vector(p)


def _vertex_normals(co, tri):
    """area weighted vertex normals of a triangle mesh (the proxy has no normals of its own)"""
    fn = np.cross(co[tri[:, 1]] - co[tri[:, 0]], co[tri[:, 2]] - co[tri[:, 0]])
    vn = np.zeros_like(co)
    for k in range(3):
        np.add.at(vn, tri[:, k], fn)
    ln = np.linalg.norm(vn, axis=1, keepdims=True)
    return vn / np.maximum(ln, 1e-12)


class _Hist:
    """
    Running median on a log-scale histogram (a sorted list would cost O(n) per insert). The median bucket moves by at
    most a step or two per insert, so it is kept incrementally (a cumulative sum per insert is slow on a large patch).
    """
    LO, RATIO, N = 1e-5, 1.04, 400
    LOGR = math.log(RATIO)

    def __init__(self):
        self.c = [0] * self.N
        self.n = 0
        self.j = 0
        self.below = 0                 # count of values in buckets below j
        self.med = 0.0

    def add(self, x):
        k = int(math.log(max(x, self.LO) / self.LO) / self.LOGR)
        k = min(self.N - 1, max(0, k))
        c = self.c
        c[k] += 1
        self.n += 1
        if k < self.j:
            self.below += 1
        half = self.n / 2.0
        # the median bucket is the first whose cumulative count reaches n / 2
        while self.below + c[self.j] < half and self.j < self.N - 1:
            self.below += c[self.j]
            self.j += 1
        while self.j > 0 and self.below >= half:
            self.j -= 1
            self.below -= c[self.j]
        self.med = self.LO * (self.RATIO ** (self.j + 0.5))


def grow(cache, seed_verts, limit, jump=JUMP, step_limit=STEP_LIMIT, max_visit=MAX_VISIT, pre=None, low=0.0,
         jump_down=0.0, zmax=None, xlim=None, skip=None):
    """
    Grows the patch from the seed vertices.
    -> dict(acc (bool array), rej (junction ring vertex ids), reason, visited, capped, median, n).
    limit: thickness limit in local units. Seed vertices that are open or above the limit make the whole find fail.
    pre: a bool mask of vertices that already belong to the patch (a growth that continues through a junction ring, see
    extend_patch).
    low: thickness below which a vertex is not part of the limb (a trunk is thicker than an arm). jump_down: a vertex
    thinner than the running median / jump_down is not part of it either (the neck and the arms leave a trunk by getting
    thin). 0 switches either off (an arm has no lower limit).
    zmax: local height above which a vertex is not part of the limb (the leg of a character that has a spine: the legs
    start below the crotch the spine found; those vertices become the junction ring). xlim: (midline x, side sign).
    skip: a bool mask of vertices that are not there for this growth (a prop): neither part of it nor its ring.
    """
    nv = cache.nv
    adj = cache.adj_list()
    th = cache.thickness
    Tl = cache.Tl
    zl = cache.co[:, 2].tolist() if zmax is not None else None
    # a limb grown from a side socket stays on its side of the midline
    xl = cache.co[:, 0].tolist() if xlim is not None else None
    xc_, xs_ = (xlim if xlim is not None else (0.0, 1.0))
    # the touching inner thighs overlap the midline by a little
    XMARGIN = 0.02 * cache.body_at(vert=seed_verts[0])[0] / cache.scale
    # 0 unseen, 1 queued, 2 accepted, 3 rejected (jump), 4 rejected (open or above the limit)
    state = bytearray(nv)
    if pre is not None:
        for v in np.nonzero(pre)[0].tolist():
            state[v] = 2                   # kept as they are, not measured again, not added to the median
    if skip is not None:
        for v in np.nonzero(skip)[0].tolist():
            state[v] = 5
    hist = _Hist()
    ok_seed = []
    for v in seed_verts:
        v = int(v)
        t = th(v)
        state[v] = 1
        if 0 < t <= limit and t >= low:
            ok_seed.append(v)
    if not ok_seed:
        cache.sync()
        return dict(acc=None, rej=[],
                    reason=rpt_("no limb here: the surface under the cursor is open or thicker than a limb"),
                    visited=len(seed_verts), capped=False)
    for v in ok_seed:
        hist.add(Tl[v])
    seedset = set(ok_seed)
    queue = list(ok_seed)
    parent = {v: v for v in ok_seed}
    head, visited, capped = 0, 0, False
    while head < len(queue):
        v = queue[head]
        head += 1
        t = th(v)
        visited += 1
        if (t < 0 or t > limit or t < low or (zl is not None and zl[v] > zmax)
                or (xl is not None and (xl[v] - xc_) * xs_ < -XMARGIN)):
            state[v] = 4
            continue
        if v not in seedset and (t > jump * hist.med or t > step_limit * Tl[parent[v]]
                                 or (jump_down > 0 and t < hist.med / jump_down)):
            state[v] = 3
            continue
        state[v] = 2
        hist.add(t)
        for w in adj[v]:
            if state[w] == 0:
                state[w] = 1
                parent[w] = v
                queue.append(w)
        if visited >= max_visit:
            capped = True
            break
    cache.sync()
    st = np.frombuffer(bytes(state), dtype=np.uint8)
    acc = st == 2
    rej = np.nonzero((st == 3) | (st == 4))[0]
    # the rejected vertices touching the patch: the junction ring
    ring = [int(v) for v in rej if any(state[w] == 2 for w in adj[v])]
    return dict(acc=acc, rej=ring, reason="", visited=visited, capped=capped, median=hist.med, n=int(acc.sum()))


def extend_patch(cache, acc, ring, limit, tries=2, **gk):
    """
    An end piece (a hand, a foot) stops at a junction whose far side is limb-like again. Continue the growth through the
    ring with a fresh median: the ring vertices (thicker than the piece, below the limit) seed a second growth that
    keeps the old patch.
    -> (acc, ring, extended: bool). The old patch is returned when the continuation fails or grows over most of the
    mesh.
    """
    extended = False
    for _ in range(tries):
        seeds = [v for v in ring if 0 < cache.T[v] <= limit]
        if len(seeds) < 3:
            break
        g = grow(cache, seeds, limit, pre=acc, **gk)
        # with a proxy the mesh may be the limb itself (a floating arm): the caller's length check refuses a runaway
        # growth then, not the share of the mesh
        nv = cache.spread_at(seeds[0])[0]
        if (g["acc"] is None or g["capped"] or (g["n"] > MAX_PATCH_FRACTION * nv and not cache.is_proxy)
                or g["n"] <= int(acc.sum()) + 3):
            break
        acc, ring, extended = g["acc"], g["rej"], True
    return acc, ring, extended


def _distance(cache, acc, sources):
    """
    Distance over the patch edges (edge lengths, local units) from the source vertices (which may lie on the
    rim outside the patch).
    """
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


def _extent(cache, acc):
    """length (world units) of the patch along its principal axis"""
    P_ = cache.co[acc]
    if len(P_) < 4:
        return 0.0
    c0 = P_.mean(axis=0)
    _u, _s, vt = np.linalg.svd(P_[::max(1, len(P_) // 4000)] - c0, full_matrices=False)
    pr = (P_ - c0) @ vt[0]
    return float(pr.max() - pr.min()) * cache.scale


def centre_line(cache, acc, ring):
    """
    -> dict(points (local, root first), radii (local), root_kind, junction (local points), length, n_bins) or None.
    """
    idx = np.nonzero(acc)[0]
    valid = idx[cache.T[idx] > 0]
    if len(valid) < 4:
        return None      # a handful of vertices (a seed clipped by zmax, a sliver) has no centre line

    # the ends of the patch by its principal axis; the root end is the one the junction ring touches, else the
    # thicker end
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
        # both ends open into something (a hand against the thigh): the thicker end
        e = max(ends, key=lambda x: x["thick"])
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
    # bin width: a few edge lengths, not below 1/50 of the length
    w = max(L / 50.0, 2.5 * cache.spread_at(valid[0])[1], 1e-6)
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
    # the first bin's centre lies half a bin inside the limb: at a body the root joint goes back to where it begins
    root = p0 - ax * (0.5 * w) if root_kind == "body" else p0
    return dict(points=[np.array(root)] + [np.array(p) for p in pts], radii=[rad[0]] + rad, root_kind=root_kind,
                junction=cache.co[comp], length=L, n_bins=len(pts))


def _prop(cache, acc, size):
    """
    A prop welded into the hand, seen on the surface of an arm's patch `acc` -> a bool mask over the cache's vertices
    that are the prop's, else None. `size`: the size of the body by its extent, which the prop may have made larger.
    """
    idx = np.nonzero(acc)[0]
    idx = idx[cache.T[idx] > 0]
    if len(idx) < 8:
        return None
    unit = size / cache.scale
    T, med = cache.T[idx], cache.med[idx]
    thin = np.nonzero(T <= PROP_THIN * np.percentile(T, 98))[0]
    if len(thin) < 8:
        return None

    def bars(on, d, origin, least):
        """
        the unbroken stretches of at least `least` among the vertices `on`, as (from, to) along the line. A stretch that
        tapers is a forearm, not a bar
        """
        s_ = (med[on] - origin) @ d
        order = np.argsort(s_)
        s_, t_ = s_[order], T[on][order]
        cuts = np.nonzero(np.diff(s_) > PROP_GAP * unit)[0] + 1
        out = []
        for part, thickness in zip(np.split(s_, cuts), np.split(t_, cuts)):
            long = part[-1] - part[0]
            if long >= least:
                slope = np.polyfit(part, thickness, 1)[0]
                if abs(slope) * long <= PROP_EVEN * np.median(thickness) + PROP_NOISE * unit / 2:
                    out.append((part[0], part[-1]))
        return out

    rng = np.random.default_rng(0)
    best, found = 0.0, None
    for i in thin[rng.integers(len(thin), size=PROP_TRIES)]:
        even = np.abs(T - T[i]) <= PROP_EVEN * T[i] + PROP_NOISE * unit
        to = med[even] - med[i]
        far = to[np.einsum("ij,ij->i", to, to) >= (PROP_LENGTH * unit) ** 2]
        if not len(far):
            continue
        d = far[rng.integers(len(far))]
        d = d / np.linalg.norm(d)
        off = med - med[i]
        near = np.linalg.norm(off - np.outer(off @ d, d), axis=1)
        on = even & (near <= PROP_STRAIGHT * T[i] / 2 + PROP_NOISE * unit / 2)
        least = max(PROP_LENGTH * unit, PROP_RADII * T[i] / 2)
        if not on.any() or np.ptp(med[on] @ d) <= max(best, least):
            continue          # too short to win: this keeps a drag quick
        length = sum(b - a for a, b in bars(on, d, med[i], least))
        if length > best:
            best, found = length, (on, med[i], least, T[i])
    if found is None:
        return None
    on, origin, least, thick = found
    # the line through all of them, not through the two that were tried
    origin = med[on].mean(axis=0)
    d = np.linalg.svd(med[on] - origin, full_matrices=False)[2][0]
    out = (cache.co[idx[on]] - origin) - np.outer((cache.co[idx[on]] - origin) @ d, d)
    # as far from the line as the bar's surface lies, and what a remesh adds
    wide = float(np.percentile(np.linalg.norm(out, axis=1), 95))
    wide = max(wide, thick / 2, 3 * PROP_NOISE * unit) + PROP_NOISE * unit
    P_ = cache.co - origin
    s_all = P_ @ d
    radial = np.linalg.norm(P_ - np.outer(s_all, d), axis=1)
    beside = acc & (radial > wide + PROP_NOISE * unit) & (radial <= wide + PROP_HAND * unit)
    prop = np.zeros(cache.nv, bool)
    for a, b in bars(on, d, origin, least):
        # no farther than the bar goes: another body or a foot may lie on the same line
        # towards each end of the line: the prop begins where nothing of the hand or arm is beside it any more (the
        # hand's end, for a bar that goes on the way the arm points)
        for way in (1.0, -1.0):
            u = s_all * way
            far = max(a * way, b * way)
            start = u[beside].max(initial=min(a * way, b * way))
            if far - start >= PROP_FREE * unit:
                prop |= (radial <= wide) & (u >= start) & (u <= far + wide)
    return prop if prop.any() else None


def object_hint(matrix_world, hint=None):
    """
    BEND_HINT is the back of a character whose own frame faces -Y; it is turned with the object, so that a character
    rotated in the scene still bends its elbow backward.
    """
    return (matrix_world.to_3x3().normalized() @ Vector(hint if hint is not None else BEND_HINT)).normalized()


def apply_bend_hint(joints, elbows, hint=BEND_HINT):
    """
    For the IK arm (one elbow): when the limb is nearly straight the elbow is placed off the shoulder-wrist line toward
    the character's back so that the IK bends the right way. Real bends (above STRAIGHT_DEG) are kept.
    -> (joints, hinted).
    """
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
    # the limb points along the hint (an arm held forward or back): bend downward
    if perp.length < 0.35:
        dn = Vector((0, 0, -1))
        perp = dn - axis * dn.dot(axis)
    perp.normalize()
    L = d1.length + d2.length
    el2 = sh + axis * d1.dot(axis) + perp * (BEND_OFFSET * L)
    return [(n0, sh, s0), (n1, el2, s1), (n2, wr, s2)] + list(joints[3:]), True


# --- the finder data of an asset: what the finder needs to know about the limb. It is stored with the asset (so it
# travels with it); these are the values of the three shipped assets.
ARM = dict(kind="limb", radius_min=0.0, radius_max=0.12, length_expected=0.70, jump=1.8, jump_down=0.0, step_limit=1.5,
           min_frac=0.7, short_frac=0.8, max_frac=1.3, hand_frac=0.279, elbow_frac=0.545, bend_hint=(0.0, 1.0, 0.0),
           side="auto", max_patch_fraction=0.7)
# the leg: the thigh is as thick as the pelvis, so it takes a tighter jump limit (1.3 to 1.5 isolate the leg) to
# stop the growth at the pelvis; hip to toe tip is about 1 m on a human; the knee bends forward (-Y)
LEG = dict(kind="limb", radius_min=0.0, radius_max=0.14, length_expected=1.0, jump=1.35, jump_down=0.0, step_limit=1.5,
           min_frac=0.85, short_frac=0.8, max_frac=1.3, hand_frac=0.2, elbow_frac=0.5, bend_hint=(0.0, -1.0, 0.0),
           side="auto", max_patch_fraction=0.45)
# the trunk (spine asset): thickness (front to back, or across the flanks) between 10 and 60 cm (a slim waist is 13 cm
# deep); arms, neck and thighs leave it by getting thin (jump_down 1.3: 1.45 and above let the thighs in, 1.1 loses a
# thin neck); length_expected is hips to neck base
SPINE = dict(kind="trunk", radius_min=0.05, radius_max=0.30, length_expected=0.55, jump=2.4, jump_down=1.3,
             step_limit=1.6, min_frac=0.55, max_frac=1.6, bend_hint=(0.0, 1.0, 0.0), side="C", max_patch_fraction=0.95)
# marked for translation here, translated where it is shown
FRAME_HINT = n_(" (the kit assumes the object's own frame: Z up, shoulders along X, facing -Y; a mesh turned in its "
                "data is not found)")
FINDERS = {"arm": ARM, "chain2": ARM, "chain3": ARM, "leg": LEG, "spine": SPINE}
# the radius limit the "Limb radius limit" setting is written against (the arm's); other limbs scale with the
# same factor
ARM_RADIUS = 0.12


def preset_of(variant):
    """
    What a variant IS for the special cases (the leg's knee and trunk rules, the spine's weights): "arm", "leg", "spine"
    or None. The shipped variants are named for it; an asset made from the artist's own bones says it in its asset data
    (kind), which contract.finder_spec_of writes into the finder data as `preset`.
    """
    fs = FINDERS.get(variant)
    if fs is not None and fs.get("preset"):
        return fs["preset"]
    return {"leg": "leg", "spine": "spine", "arm": "arm", "chain2": "arm", "chain3": "arm"}.get(variant)


def is_leg(variant):
    return preset_of(variant) == "leg"


def finder_spec(part, override=None):
    """the finder data of a variant: the asset's "finder" block (override) over the defaults of that variant"""
    fs = dict(FINDERS.get(part, ARM))
    if override:
        fs.update(override)
    return fs


def part_len(max_radius, fs=ARM):
    # a thicker limb (a larger radius limit) is longer too
    return fs["length_expected"] * max_radius / ARM_RADIUS


def min_length(max_radius, fs=ARM):
    return fs["min_frac"] * part_len(max_radius, fs)


def max_length(max_radius, fs=ARM):
    return fs["max_frac"] * part_len(max_radius, fs)


def _without_prop(cache, sv, hit, max_radius, fs, zmax, xlim):
    """
    The arm of `hit` (a patch and its centre line) without a prop welded into its hand -> (hit, max_radius) with the
    centre line of the arm alone, or None when there is no prop or no arm is left. The patch keeps the prop, so that it
    is bound with the hand.
    """
    size = cache.body_at(vert=sv[0])[0]
    cl = hit["cl"]
    # an arm that is refused all the same is grown again at every move of the cursor, and with other limits: the search
    # for the bar would be most of the time
    last = cache.prop_cache
    if last is None or last[0] != size or not np.array_equal(last[1], hit["acc"]):
        last = cache.prop_cache = (size, hit["acc"], _prop(cache, hit["acc"], size))
    prop = last[2]
    if prop is None:
        return None
    seeds = [v for v in sv if not prop[v]]
    if not seeds:
        return None
    # a prop counted for the size of the body, and the limits grew with it: take both from the body alone
    own = size if cache.bodies else _size_of(float(np.ptp(cache.co[~prop], axis=0).max()) * cache.scale)
    max_radius *= own / size
    limit = 2.0 * fs["radius_max"] * max_radius / ARM_RADIUS / cache.scale
    # grown again without the prop, which had its share in the running median and so in where the body begins
    g = grow(cache, seeds, limit, jump=fs["jump"], step_limit=fs["step_limit"], jump_down=fs["jump_down"], zmax=zmax,
             xlim=xlim, skip=prop)
    if g["acc"] is None or g["capped"]:
        return None
    arm = centre_line(cache, g["acc"], g["rej"])
    if arm is None:
        return None
    length = arm["length"] * cache.scale
    least = min_length(max_radius, fs)
    if cl["length"] * cache.scale <= max_length(max_radius, fs):
        least = PROP_KEEP * part_len(max_radius, fs)
    if not least <= length <= max_length(max_radius, fs):
        return None
    # with the ends of the bar, where the ray inward runs its whole length: they are too thick for the growth, and would
    # stay behind when the hand moves
    acc = hit["acc"] | g["acc"] | prop
    return dict(hit, acc=acc, cl=arm, n=int(acc.sum()), prop=True), max_radius


def find_limb(cache, seed_poly, seed_point, part="arm", flip=False, max_radius=0.12, spec=None, hand_frac=None,
              elbow_frac=None, bend_hint=True, fspec=None, zmax=None, xlim=None):
    """
    The limb patch under the cursor. seed_poly: polygon index of the cursor ray's first hit on cache.obj (ignored with a
    proxy: the nearest proxy face to seed_point is used); seed_point: world hit point. fspec: the finder data of the
    asset (limits, proportions, see ARM / LEG).
    -> dict(ok, reason, points, radii, joints, arc, obj, length, root_end, c0, ms, casts, bends, ...), plus `acc` (patch
    vertex mask) and `junction` (world points) for the preview.
    """
    t0 = time.perf_counter()
    fs = fspec or finder_spec(part)
    spec = spec or tube.SPECS[part]
    out = dict(ok=False, reason="", part=part, casts=0, ms=0.0, points=[], radii=[], joints=[], bends=[], obj=cache.obj,
               c0=Vector(seed_point), r0=0.0, root_end="", tip_end="", length=0.0, flipped=bool(flip), finder="limb",
               patch_verts=0, seed_t=None, proxy=cache.is_proxy)
    n0 = cache.casts
    if cache.is_proxy:
        seed_poly = cache.nearest_face(seed_point)
        if seed_poly is None:
            out["reason"] = rpt_("the cursor is not on a face")
            return _fin(out, cache, n0, t0)
    sv = cache.face_verts(seed_poly)
    if len(sv) == 0:
        out["reason"] = rpt_("the cursor is not on a face")
        return _fin(out, cache, n0, t0)
    max_radius = max_radius * cache.body_at(vert=sv[0])[0]          # size of the body under the seed
    rs = max_radius / ARM_RADIUS
    rmax = fs["radius_max"] * rs
    limit = 2.0 * rmax / cache.scale
    low = 2.0 * fs["radius_min"] * rs / cache.scale
    # a patch grown for the leg is no patch for the arm
    key = (fs["kind"], preset_of(part) if preset_of(part) in ("leg", "spine") else "arm", round(limit, 6),
           None if zmax is None else round(zmax, 4), None if xlim is None else (round(xlim[0], 4), xlim[1]))
    hit = cache.patch_cache.get(key)
    # a seed face inside the patch grown last reuses it: moving along a limb costs nothing
    if hit is None or not hit["acc"][sv].all():
        g = grow(cache, sv, limit, jump=fs["jump"], step_limit=fs["step_limit"], low=low, jump_down=fs["jump_down"],
                 zmax=zmax, xlim=xlim)
        out["visited"] = g["visited"]
        if g["acc"] is None:
            out["reason"] = g["reason"]
            return _fin(out, cache, n0, t0)
        if g["capped"]:
            out["reason"] = rpt_("mesh too dense for a live search (%d vertices visited)") % g["visited"]
            return _fin(out, cache, n0, t0)
        if (g["n"] > fs["max_patch_fraction"] * cache.spread_at(sv[0])[0]
                and (not cache.is_proxy or _extent(cache, g["acc"]) > max_length(max_radius, fs))):
            # a thigh is as thick as the pelvis: with the arm's limits the growth runs over the whole body (the leg
            # has a jump limit of its own, LEG). With a proxy the mesh may BE the limb (a floating arm fused into
            # one skin by the voxel remesh), so a big patch is refused only when its straight extent is longer than
            # the limb can be
            share = int(fs["max_patch_fraction"] * 100)
            out["reason"] = rpt_("no limb here: the patch grew over the whole mesh (more than %d %% of it)") % share
            return _fin(out, cache, n0, t0)
        acc, ring, ext = g["acc"], g["rej"], False
        cl = centre_line(cache, acc, ring)
        if cl is None or cl["length"] * cache.scale < fs.get("short_frac", 0.8) * part_len(max_radius, fs):
            # hand aim: a short end piece. Continue through its junction into the parent limb; the hand becomes the tip
            acc2, ring2, ext = extend_patch(cache, acc, ring, limit, jump=fs["jump"], step_limit=fs["step_limit"],
                                            low=low, jump_down=fs["jump_down"], zmax=zmax, xlim=xlim)
            if ext:
                cl2 = centre_line(cache, acc2, ring2)
                if (cl2 is not None and (cl is None or cl2["length"] > cl["length"])
                        and cl2["length"] * cache.scale <= max_length(max_radius, fs)):
                    acc, ring, cl = acc2, ring2, cl2
                else:
                    ext = False
        hit = dict(acc=acc, cl=cl, n=int(acc.sum()), median=g["median"], extended=ext)
        # only an arm has a hand to hold something
        if cl is not None and preset_of(part) == "arm":
            found = _without_prop(cache, sv, hit, max_radius, fs, zmax, xlim)
            if found is not None:
                hit, hit["max_radius"] = found
        cache.patch_cache = {key: hit}
    max_radius = hit.get("max_radius", max_radius)
    rmax = fs["radius_max"] * max_radius / ARM_RADIUS
    out["prop"] = hit.get("prop", False)
    out["patch_verts"] = hit["n"]
    out["acc"] = hit["acc"]
    out["extended"] = hit.get("extended", False)
    cl = hit["cl"]
    if cl is None:
        out["reason"] = rpt_("no limb found (patch of %d vertices has no centre line)") % hit["n"]
        cache.patch_cache = {}
        return _fin(out, cache, n0, t0)
    s = cache.scale
    pts = [cache.to_world(p) for p in cl["points"]]
    rad = [r * s for r in cl["radii"]]
    if flip:
        pts, rad = pts[::-1], rad[::-1]
    arc = tube._arc(pts)
    L = arc[-1]
    out["points"], out["radii"] = pts, rad
    if L < min_length(max_radius, fs):
        out["reason"] = rpt_("too short for this asset (%.0f cm): an end piece such as a hand or a foot; "
                             "the limb above it is not reached") % (L * 100)
        # a refused patch must not be reused for a later seed that lies inside it (the torso swallows the arms)
        cache.patch_cache = {}
        return _fin(out, cache, n0, t0)
    if L > max_length(max_radius, fs):
        out["reason"] = rpt_("too long for this asset (%.0f cm): another limb, the torso or a body") % (L * 100)
        cache.patch_cache = {}
        return _fin(out, cache, n0, t0)
    if float(np.median(rad)) > rmax:
        out["reason"] = rpt_("too thick for a limb (median radius %.0f cm)") % (float(np.median(rad)) * 100)
        cache.patch_cache = {}
        return _fin(out, cache, n0, t0)
    plan, bends = tube.plan_joints(pts, arc, rad, spec, hand_frac if hand_frac is not None else fs["hand_frac"],
                                   elbow_frac if elbow_frac is not None else fs["elbow_frac"],
                                   use_bends=not is_leg(part))
    if is_leg(part) and len(plan) >= 3:
        plan, out["knee_from_thickness"] = tube.refine_knee(plan, arc, rad)
    if xlim is not None and is_leg(part):
        # a leg whose centre line crosses to the other side of the midline is the other leg's tissue, or a body that
        # does not suit the plane: refuse, never accept it
        far_side = [p_ for p_ in pts[1:] if (cache.M.inverted() @ p_).x * 1.0
                    and ((cache.M.inverted() @ p_).x - xlim[0]) * xlim[1]
                    < -0.02 * (max_radius / ARM_RADIUS) / cache.scale]
        xs_ = [abs((cache.M.inverted() @ p_).x - xlim[0]) for p_ in pts]
        if not far_side and float(np.median(xs_)) * cache.scale < 0.03 * (max_radius / ARM_RADIUS):
            # a leg lying ON the midline is two legs fused (the touching thighs of an A-posed body), not one leg
            far_side = pts[1:]
        if far_side:
            out["reason"] = rpt_("the leg lies on or across the body's midline "
                                 "(the touching thighs were taken for one leg): no leg here")
            cache.patch_cache = {}
            return _fin(out, cache, n0, t0)
    joints = [(n, tube.point_at(pts, arc, sv_), sv_) for n, sv_ in plan]
    hinted = False
    if bend_hint:
        hint = object_hint(cache.M, fs["bend_hint"])      # the object's frame
        joints, hinted = apply_bend_hint(joints, spec["elbows"], hint=hint)
    out.update(ok=True, arc=arc, length=L, bends=bends, joints=joints, hinted=hinted,
               root_end=("flipped" if flip else cl["root_kind"]), tip_end="-", inside_volume=cl["root_kind"] == "body",
               junction=[cache.to_world(p) for p in cl["junction"]], r0=float(np.median(rad)))
    return _fin(out, cache, n0, t0)


def _ring_zone(cache, ring, zlo, span, wh, xc, z_min_frac=None, z_max_frac=None, lateral=None, central=None):
    """
    junction ring vertices (local coordinates) inside a zone of the trunk: heights as fractions of the trunk span above
    zlo, lateral = a minimum |x - xc| as a share of the half width wh, central = a maximum |x - xc| as a share of wh
    """
    if len(ring) == 0:
        return np.zeros((0, 3))
    P_ = cache.co[ring]
    keep = np.ones(len(P_), bool)
    if z_min_frac is not None:
        keep &= P_[:, 2] >= zlo + z_min_frac * span
    if z_max_frac is not None:
        keep &= P_[:, 2] <= zlo + z_max_frac * span
    if lateral is not None:
        keep &= np.abs(P_[:, 0] - xc) >= lateral * wh
    if central is not None:
        keep &= np.abs(P_[:, 0] - xc) <= central * wh
    return P_[keep]


def find_trunk(cache, seed_poly, seed_point, flip=False, max_radius=0.12, fspec=None):
    """
    The trunk (spine asset) under the cursor: a patch grown with limits of its own (SPINE: thickness window, jump up and
    down), then read as a body with its limb junctions. The character frame is the object's own (Z up, X to the
    character's left, facing -Y: an assumption, as for the bend hint). From the patch:
      * crotch: the highest height at which the patch splits into two lobes (the thighs that leaked in) in x; the trunk
        starts there;
      * neck socket: junction ring vertices at the top, near the midline; shoulder sockets: ring vertices in the
        upper part at the lateral extremes, one per side; hip sockets: the thigh lobes below the crotch (their
        medial centres), one per side;
      * a socket the rings do not give is estimated from the patch proportions and flagged (`estimated`).
    -> dict like find_limb (ok, reason, points, radii, joints (pelvis, spine_1, spine_2, chest, neck_base), acc, ...)
       plus socket_points = [(name, world position, kind, side, estimated)].
    """
    t0 = time.perf_counter()
    fs = fspec or SPINE
    out = dict(ok=False, reason="", part="spine", casts=0, ms=0.0, points=[], radii=[], joints=[], bends=[],
               obj=cache.obj, c0=Vector(seed_point), r0=0.0, root_end="", tip_end="", length=0.0, flipped=False,
               finder="trunk", patch_verts=0, seed_t=None, proxy=cache.is_proxy, socket_points=[])
    n0 = cache.casts
    if cache.is_proxy:
        seed_poly = cache.nearest_face(seed_point)
        if seed_poly is None:
            out["reason"] = rpt_("the cursor is not on a face")
            return _fin(out, cache, n0, t0)
    sv = cache.face_verts(seed_poly)
    if len(sv) == 0:
        out["reason"] = rpt_("the cursor is not on a face")
        return _fin(out, cache, n0, t0)
    max_radius = max_radius * cache.body_at(vert=sv[0])[0]          # size of the body under the seed
    rs = max_radius / ARM_RADIUS
    limit = 2.0 * fs["radius_max"] * rs / cache.scale
    low = 2.0 * fs["radius_min"] * rs / cache.scale
    key = ("trunk", round(limit, 6))
    hit = cache.patch_cache.get(key)
    if hit is None or not hit["acc"][sv].all():
        g = grow(cache, sv, limit, jump=fs["jump"], step_limit=fs["step_limit"], low=low, jump_down=fs["jump_down"])
        out["visited"] = g["visited"]
        if g["acc"] is None:
            out["reason"] = rpt_("no trunk here: the surface under the cursor is open, thinner or thicker than a trunk")
            return _fin(out, cache, n0, t0)
        if g["capped"]:
            out["reason"] = rpt_("mesh too dense for a live search (%d vertices visited)") % g["visited"]
            return _fin(out, cache, n0, t0)
        hit = dict(acc=g["acc"], ring=np.array(g["rej"], dtype=int), n=int(g["acc"].sum()), trunk=None)
        cache.patch_cache = {key: hit}
    acc, ring = hit["acc"], hit["ring"]
    out["patch_verts"], out["acc"] = hit["n"], acc
    if hit["trunk"] is None:
        hit["trunk"] = _read_trunk(cache, acc, ring, fs, rs)
    tr = hit["trunk"]
    if tr["reason"]:
        out["reason"] = tr["reason"]
        cache.patch_cache = {}
        return _fin(out, cache, n0, t0)
    sh = {n: np.array(p_) for n, p_, _k, _s, _e in tr["sockets"]}
    dl = sh["shoulder_L"] - sh["shoulder_R"]
    if abs(dl[1]) > abs(dl[0]) or abs(dl[2]) > abs(dl[0]):
        # the kit assumes the object's own frame: Z up, shoulders along X, facing -Y. A mesh turned in its data fails
        # here; say so instead of building a rig
        apart = tuple(abs(dl[i]) * cache.scale * 100 for i in range(3))
        out["reason"] = rpt_("this mesh is not in the frame the kit assumes (Z up, shoulders along X, facing -Y): "
                             "the shoulders are %.0f cm apart along X, %.0f cm along Y, %.0f cm along Z. Rotate "
                             "the object, not its data") % apart
        cache.patch_cache = {}
        return _fin(out, cache, n0, t0)
    s = cache.scale
    pts = [cache.to_world(p) for p in tr["points"]]
    rad = [r * s for r in tr["radii"]]
    arc = tube._arc(pts)
    L = arc[-1]
    out["points"], out["radii"] = pts, rad
    exp = fs["length_expected"] * rs
    if L < fs["min_frac"] * exp:
        reason = rpt_("too short for a trunk (%.0f cm, expected about %.0f cm): a piece of a limb or a head%s")
        out["reason"] = reason % (L * 100, exp * 100, rpt_(FRAME_HINT))
        cache.patch_cache = {}
        return _fin(out, cache, n0, t0)
    if L > fs["max_frac"] * exp:
        reason = rpt_("too long for a trunk (%.0f cm, expected about %.0f cm): legs or arms are part of the patch%s")
        out["reason"] = reason % (L * 100, exp * 100, rpt_(FRAME_HINT))
        cache.patch_cache = {}
        return _fin(out, cache, n0, t0)
    names = ["pelvis", "spine_1", "spine_2", "chest", "neck_base"]
    fr = [0.0, 0.22, 0.47, 0.75, 1.0]
    joints = [(n, tube.point_at(pts, arc, f * L), f * L) for n, f in zip(names, fr)]
    socks = [(n, cache.to_world(p), kind, side, est) for n, p, kind, side, est in tr["sockets"]]
    out.update(ok=True, arc=arc, length=L, joints=joints, root_end="trunk", tip_end="neck", inside_volume=True,
               socket_points=socks, r0=float(np.median(rad)), junction=[cache.to_world(p) for p in tr["junction"]],
               crotch=tr["crotch"], xc=tr["xc"], zc=tr["zc"], zlo=tr["zlo"], zhi=tr["zhi"], hinted=False)
    return _fin(out, cache, n0, t0)


def _read_trunk(cache, acc, ring, fs, rs):
    """the geometry of a trunk patch: dict(reason, points (local, hips to neck), radii, sockets, junction, crotch)"""
    idx = np.nonzero(acc)[0]
    valid = idx[cache.T[idx] > 0]
    if len(valid) < 30:
        return dict(reason=rpt_("no trunk here: the patch has only %d vertices") % len(valid))
    co = cache.co[valid]
    med = cache.med[valid]
    z = co[:, 2]
    zlo, zhi = float(np.percentile(z, 0.5)), float(np.percentile(z, 99.5))
    sc = cache.scale
    xc = float(np.median(med[:, 0]))
    upper = z > zlo + 0.5 * (zhi - zlo)
    wh = float(np.percentile(np.abs(co[upper, 0] - xc), 95)) if upper.any() else 0.1 * rs / sc
    # crotch: the highest height at which the patch is two lobes in x, counted from the bottom upwards while they
    # stay two lobes
    H = zhi - zlo
    nb = 60
    bw = H / nb
    bi = np.minimum(((z - zlo) / bw).astype(int), nb - 1)
    two = np.zeros(nb, bool)
    mbin = bi
    for b in range(nb // 2):
        # two thighs leaked into the patch: the medial x of their vertices sits in two tight groups, one each side of
        # the midline (a thigh's medial points lie on its axis). A torso with a hole strip in the middle has medial x
        # spread over its whole width: not tight.
        mx = med[mbin == b, 0] - xc
        l_, r_ = mx[mx < 0], mx[mx > 0]
        if len(l_) < 4 or len(r_) < 4:
            continue
        ml, mr = abs(l_.mean()), r_.mean()
        if (min(ml, mr) > 0.03 * rs / sc and l_.std() < 0.4 * ml and r_.std() < 0.4 * mr
                and ml < 0.8 * wh and mr < 0.8 * wh):
            two[b] = True
    zc = zlo
    run = 0
    b = 0
    while b < nb // 2:
        if two[b]:
            run = b + 1
        elif b > run + 1:
            break
        b += 1
    crotch = False
    if run > 0:
        zc = zlo + (run + 0.5) * bw
        crotch = True
    span = zhi - zc
    if span * sc < 0.15 * rs:
        return dict(reason=rpt_("no trunk here: the patch is only %.0f cm high") % (span * sc * 100))
    # sockets
    socks, junction = [], []
    ym = float(np.median(med[:, 1]))
    # neck: ring vertices in the top 12 % of the span near the midline
    nk = _ring_zone(cache, ring, zc, span, wh, xc, z_min_frac=0.88, central=0.45)
    if len(nk) >= 3:
        neck = nk.mean(axis=0)
        neck[0] = xc
        est_n = False
        junction.append(nk)
    else:
        top = co[z > zhi - 0.03 * H]
        neck = np.array([xc, float(top[:, 1].mean()) if len(top) else ym, zhi])
        est_n = True
    socks.append(("neck", neck - np.array([0, 0, 0.01 * rs / sc]), "head_root", "C", est_n))
    # shoulders: upper ring vertices at the lateral extremes, one side each
    for side, sign in (("L", 1.0), ("R", -1.0)):
        r_ = _ring_zone(cache, ring, zc, span, wh, xc, z_min_frac=0.6, z_max_frac=0.98, lateral=0.45)
        r_ = r_[(r_[:, 0] - xc) * sign > 0] if len(r_) else r_
        if len(r_) >= 3:
            p = r_.mean(axis=0)
            est = False
            junction.append(r_)
        else:
            sel = upper & ((co[:, 0] - xc) * sign > 0.8 * wh)
            p = np.array([xc + sign * wh * 1.05, float(med[sel, 1].mean()) if sel.any() else ym, zc + 0.82 * span])
            est = True
        socks.append(("shoulder_" + side, p, "limb_root", side, est))
    # hips: the thigh lobes below the crotch (their medial centres), else proportions of the pelvis
    for side, sign in (("L", 1.0), ("R", -1.0)):
        band = (z >= zc - 0.1 * span) & (z <= zc + 0.02 * span) & ((co[:, 0] - xc) * sign > 0.0)
        r_ = _ring_zone(cache, ring, zc, span, wh, xc, z_max_frac=0.12, lateral=0.15)
        r_ = r_[(r_[:, 0] - xc) * sign > 0] if len(r_) else r_
        if band.sum() >= 6:
            m = med[band].mean(axis=0)
            p = np.array([m[0], m[1], zc + 0.08 * span])
            est = False
        elif len(r_) >= 3:
            m = r_.mean(axis=0)
            p = np.array([m[0], m[1], zc + 0.08 * span])
            est = False
            junction.append(r_)
        else:
            p = np.array([xc + sign * 0.45 * wh, ym, zc + 0.08 * span])
            est = True
        socks.append(("hip_" + side, p, "leg_root", side, est))
    hp = {n: p for n, p, _k, _s, _e in socks}
    pelvis = np.array([xc, 0.5 * (hp["hip_L"][1] + hp["hip_R"][1]), 0.5 * (hp["hip_L"][2] + hp["hip_R"][2])])
    top = socks[0][1]
    # the centre line: the medial centre of the trunk at each height between the pelvis and the neck base
    zs = np.linspace(pelvis[2], top[2], 9)
    pts, rad = [], []
    for zk in zs:
        band = np.abs(z - zk) <= 0.05 * span
        if band.sum() < 3:
            pts.append(np.array([xc, ym, zk]))
            rad.append(0.1 * rs / sc)
        else:
            pts.append(np.array([xc, float(med[band, 1].mean()), zk]))
            rad.append(float(cache.T[valid[band]].mean() / 2.0))
    pts[0] = pelvis
    pts[-1] = np.array([xc, float(top[1]), float(top[2])])
    pts_l = [np.array(p) for p in pts]
    jn = np.concatenate(junction) if junction else np.zeros((0, 3))
    return dict(reason="", points=pts_l, radii=rad, sockets=socks, junction=jn, crotch=crotch, zc=zc, zlo=zlo,
                zhi=zhi, xc=xc, wh=wh)


def _fin(out, cache, n0, t0):
    out["casts"] = cache.casts - n0
    out["ms"] = (time.perf_counter() - t0) * 1000.0
    return out


def patch_triangles(cache, acc, points=None):
    """
    World-space triangles of the patch (all three corners kept): array Nx3x3, pushed 1.5 mm along the normals so that
    they lie over the surface. With `points` (the planned centre line, root first, world space) only the stretch the
    planned bones run through is kept: vertices whose nearest line point is the root and that lie behind it (the chest
    behind a shoulder, the forearm behind a wrist socket) are left out.
    """
    keep = acc
    M = np.array(cache.M)
    if points is not None and len(points) >= 2:
        idx = np.nonzero(acc)[0]
        cw = cache.co[idx] @ M[:3, :3].T + M[:3, 3]
        P = np.array([tuple(p) for p in points])
        nearest = np.empty(len(idx), np.int64)
        for a0 in range(0, len(idx), 20000):                 # chunks: all vertices x all points at once is large
            d = np.linalg.norm(cw[a0:a0 + 20000, None, :] - P[None, :, :], axis=2)
            nearest[a0:a0 + 20000] = d.argmin(axis=1)
        d0 = P[1] - P[0]
        d0 = d0 / max(np.linalg.norm(d0), 1e-12)
        ok = (nearest > 0) | (((cw - P[0]) @ d0) >= 0.0)
        keep = np.zeros_like(acc)
        keep[idx[ok]] = True
    tv = cache.tri[keep[cache.tri].all(axis=1)]
    if len(tv) == 0:
        return np.zeros((0, 3, 3))
    co = cache.co[tv] + cache.nrm[tv] * (0.0015 / cache.scale)
    return co @ M[:3, :3].T + M[:3, 3]
