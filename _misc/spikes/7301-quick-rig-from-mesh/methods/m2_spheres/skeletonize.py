"""skeletonize.py - method m2_spheres: centre lines from inside spheres found by ray casting
(shrinking-ball medial points), then sphere graph, minimum spanning tree and spur pruning.

Purpose
    skeletonize(objects, **params) -> centre-line graph dict (format of TRACK.md: "nodes" [x,y,z,radius],
    "edges", plus a "stats" entry with timings and counts that the scorer ignores).
    Runs inside Bforartists/Blender with only bpy, bmesh, mathutils, numpy.  Several objects are one shape.
    World space (matrix_world is applied), whatever the units.  Everything is relative to the bounding box
    diagonal, so scale and rotation do not change the result (except through random sampling).

Idea followed (published, from memory, no code copied):
    * Shrinking-ball medial axis: Ma, Bajaj, Bhattacharya et al., "Efficient computation of the medial axis
      of a 3D point cloud / mesh by shrinking balls" (Ma, Bajaj, Ju 2012, "Computing the medial axis of a
      point cloud by shrinking balls").  Start with a ball tangent at a surface point p, on the inward
      normal, as large as the first ray hit allows; while the ball holds another surface point q closer
      than its radius, shrink it so that it touches p and q.  The result is a maximal inside sphere.
    * The angle at the centre between the two contact points (separation angle) as a noise filter: the
      "angle / lambda medial axis" idea (Chazal and Lieutier 2005; Giesen, Miklos, Pauly 2009).
    * Spur pruning by branch length against the local radius: the usual "scale axis"/"pruning by
      thickness" family idea.  Graph by minimum spanning tree over validated neighbour links.
    Licence situation of these ideas: published algorithms, no patent known to me; "not checked" formally.

How it connects
    run_all.py calls skeletonize() for each test mesh; draw_pics.py and score_all.py use its output files.

Steps (timings are reported by step in result["stats"]):
    build    gather world-space triangles, BVH tree, face normals
    spheres  for sampled triangles: exposure test (is the point inside another shell?), inward ray,
             ball shrinking (BVH nearest-point queries); output = list of (centre, radius, angle)
    extract  angle filter, greedy thinning of spheres by radius, validated neighbour links
             (segment must lie inside the volume with clearance), minimum spanning tree, bridging of
             pieces, optional loop closing
    prune    "Detail": remove short leaf branches (length against radius at the junction)

Limits
    * The mesh surface normals must point outwards (consistent winding); inside-out meshes are not repaired.
    * Flat sheets (thickness much smaller than width): the spheres have the half thickness as radius and
      the medial points form a sheet, not a line.  The graph then becomes a tree through the sheet.
    * Pure Python loops around BVH queries: ~100k queries per second.
"""
import math
import time
import heapq

import numpy as np

try:
    import bpy
    import mathutils
    from mathutils.bvhtree import BVHTree
    from mathutils.kdtree import KDTree
except ImportError:  # the module is also imported by plain Python for the helpers only
    bpy = None

DEFAULTS = dict(
    detail=0.6,          # 0..1, one strength for pruning: 0 = very few branches, 1 = everything found
    max_samples=40000,   # surface samples (triangle centres) at most
    seed=1,
    smooth_angle=15.0,   # faces whose corner normals deviate less than this use blended normals
    refine_budget=60000, # extra samples on long triangles, at most
    refine_max=12,       # barycentric grid size on one long triangle
    shrink_tol=0.02,     # ball is accepted when nothing is closer than (1 - tol) * radius
    scale=1.35,          # scale-axis factor: a sphere inside another one grown by this factor is absorbed
    avg_frac=0.5,        # nodes are moved to the mean of the spheres within this fraction of their radius
    min_spacing=0.0035,  # ... but not closer than this fraction of the bounding box diagonal
    link_clear=0.5,      # a link must keep this fraction of the interpolated radius from the surface
    close_loops=True,
)


def detail_params(detail):
    """One strength -> the two internal thresholds.

    angle (degrees): medial spheres whose two contact points are seen from the centre under a smaller angle
    are noise from surface bumps and removed.   spur k: a leaf branch is removed when its length (plus the
    end radius) is shorter than k times the radius at the junction it hangs on.
    """
    d = min(max(detail, 0.0), 1.0)
    angle = 40.0 * (1.0 - d) ** 1.0
    k = 4.0 * (1.0 - d) ** 2.0
    return angle, k


# ----------------------------------------------------------------------------------------------
def gather(objects):
    """World-space vertices (V, float64 Nx3) and triangles (F, int Mx3) of all objects as one shape."""
    dg = bpy.context.evaluated_depsgraph_get()
    Vs, Fs, off = [], [], 0
    for ob in objects:
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        nv, nt = len(me.vertices), len(me.loop_triangles)
        if nv == 0 or nt == 0:
            ev.to_mesh_clear()
            continue
        co = np.empty(nv * 3, np.float64)
        me.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3)
        tri = np.empty(nt * 3, np.int64)
        me.loop_triangles.foreach_get('vertices', tri)
        tri = tri.reshape(-1, 3)
        M = np.array(ob.matrix_world, np.float64)
        co = co @ M[:3, :3].T + M[:3, 3]
        if np.linalg.det(M[:3, :3]) < 0:   # mirrored object: winding flips, keep normals outward
            tri = tri[:, ::-1]
        Vs.append(co)
        Fs.append(tri + off)
        off += nv
        ev.to_mesh_clear()
    return np.vstack(Vs), np.vstack(Fs)


# ----------------------------------------------------------------------------------------------
def hidden_faces(V, F, bvh, diag, which):
    """For the faces in `which`: True where the face centre lies inside another part of the shape.
    Test: from just outside the face, three rays; a first hit on a BACK face means 'inside something'.
    (Exposed points of a closed shell only ever see front faces first.)"""
    eps = 2e-5 * diag
    Vec = mathutils.Vector
    P3 = V[F[which]]
    cr = np.cross(P3[:, 1] - P3[:, 0], P3[:, 2] - P3[:, 0])
    ln = np.linalg.norm(cr, axis=1)
    nrm = cr / np.maximum(ln, 1e-30)[:, None]
    e1 = P3[:, 1] - P3[:, 0]
    t1 = e1 / np.maximum(np.linalg.norm(e1, axis=1), 1e-30)[:, None]
    cen = P3.mean(1)
    out = np.zeros(len(which), bool)
    for k in range(len(which)):
        po = Vec(cen[k] + nrm[k] * eps)
        for dvec in (nrm[k], nrm[k] + 0.8 * t1[k], nrm[k] - 0.8 * t1[k]):
            dv = Vec(dvec)
            dv.normalize()
            loc, hn, fi, dist = bvh.ray_cast(po, dv)
            if loc is not None and hn.dot(dv) > 0.0:
                out[k] = True
                break
    return out


def make_spheres(V, F, bvh, diag, p):
    """Shrinking-ball medial spheres from sampled triangle centres (plus refinement samples on long triangles).

    Returns arrays C (n,3) centres, R (n,) radii, A (n,) separation angle in degrees, and counts.
    Invariants: a sphere touches its start point p (on the surface) and a second contact point q; no
    surface point is nearer to the centre than (1 - tol) * radius (so it is an inside, maximal sphere).
    Normal used at a sample: the face normal on faceted faces; on smooth faces (every corner normal within
    15 degrees of the face normal) the corner normals blended at the sample point, so that twisted or
    tapered swept tubes do not tilt the inward ray off the axis.
    """
    rng = np.random.default_rng(p['seed'])
    tri_pts = V[F]
    n_all = np.cross(tri_pts[:, 1] - tri_pts[:, 0], tri_pts[:, 2] - tri_pts[:, 0])
    area2 = np.linalg.norm(n_all, axis=1)
    ok = area2 > 1e-14 * diag * diag
    fn = np.zeros_like(n_all)
    fn[ok] = n_all[ok] / area2[ok][:, None]
    # vertex normals: sum of face normals weighted by area (n_all is 2 * area * normal)
    vn = np.zeros_like(V)
    for c in range(3):
        np.add.at(vn, F[:, c], n_all)
    vl = np.linalg.norm(vn, axis=1)
    vn = vn / np.maximum(vl, 1e-30)[:, None]
    cosv = np.stack([(vn[F[:, c]] * fn).sum(1) for c in range(3)], 1)
    smooth_face = cosv.min(1) >= math.cos(math.radians(p['smooth_angle']))
    longest = np.maximum.reduce([np.linalg.norm(tri_pts[:, 1] - tri_pts[:, 0], axis=1),
                                 np.linalg.norm(tri_pts[:, 2] - tri_pts[:, 1], axis=1),
                                 np.linalg.norm(tri_pts[:, 0] - tri_pts[:, 2], axis=1)])
    good = np.nonzero(ok)[0]
    if len(good) > p['max_samples']:
        good = rng.choice(good, p['max_samples'], replace=False)
    good.sort()

    eps = 2e-5 * diag          # BVH works in float32: start rays a little off the surface
    tol = p['shrink_tol']
    ray = bvh.ray_cast
    near = bvh.find_nearest
    Vec = mathutils.Vector
    cnt = dict(hidden=0, no_ray=0, front_first=0)

    def one(pk, n, t):
        """one sphere from the surface point pk with unit normal n (t: a unit tangent); None if rejected"""
        po = Vec(pk + n * eps)
        # exposure: from just outside, no ray may first hit a BACK face (we would be inside another shell)
        for dvec in (n, n + 0.8 * t, n - 0.8 * t):
            dv = Vec(dvec)
            dv.normalize()
            loc, hn, fi, dist = ray(po, dv)
            if loc is not None and hn.dot(dv) > 0.0:
                cnt['hidden'] += 1
                return None
        dv = Vec(-n)
        loc, hn, fi, dist = ray(Vec(pk - n * eps), dv)     # inward ray
        if loc is None:
            cnt['no_ray'] += 1
            return None      # the ray escaped through a hole
        if hn.dot(dv) <= 0.0:
            cnt['front_first'] += 1
            return None      # hit a front face first: not a clean inside ray (open end or overlapping shell)
        r = 0.5 * (dist + eps)
        q2 = np.array(loc)
        c = pk - n * r
        for _ in range(24):
            nl, nn_, ni, nd = near(Vec(c))
            if nl is None or nd >= r * (1.0 - tol):
                break
            q = np.array(nl)
            v = pk - q
            den = 2.0 * float(np.dot(n, v))
            if den <= 1e-9 * r:
                break
            rn = float(np.dot(v, v)) / den
            if not (0.0 < rn < r * (1.0 - 1e-6)):
                break
            r = rn
            c = pk - n * r
            q2 = q
        a = pk - c
        b = q2 - c
        cosang = float(np.dot(a, b)) / max(float(np.linalg.norm(a) * np.linalg.norm(b)), 1e-30)
        return c, r, math.degrees(math.acos(max(-1.0, min(1.0, cosang))))

    def normal_at(f, bary):
        if smooth_face[f]:
            nn = bary[0] * vn[F[f, 0]] + bary[1] * vn[F[f, 1]] + bary[2] * vn[F[f, 2]]
            l = float(np.linalg.norm(nn))
            if l > 1e-12:
                return nn / l
        return fn[f]

    outC, outR, outA = [], [], []
    budget = p['refine_budget']
    refined = 0
    third = np.array([1 / 3, 1 / 3, 1 / 3])
    for f in good:
        P3 = tri_pts[f]
        pk = P3.mean(0)
        n = normal_at(f, third)
        e1 = P3[1] - P3[0]
        t = e1 / max(float(np.linalg.norm(e1)), 1e-30)
        res = one(pk, n, t)
        if res is None:
            continue
        outC.append(res[0])
        outR.append(res[1])
        outA.append(res[2])
        # refinement: a triangle much longer than the sphere it carries needs more samples along it
        r0 = res[1]
        if longest[f] > 2.0 * r0 and budget > 0:
            m = int(min(p['refine_max'], math.ceil(longest[f] / max(r0, 1e-12))))
            for ia in range(m + 1):
                for ib in range(m + 1 - ia):
                    bary = np.array([ia / m, ib / m, 1.0 - (ia + ib) / m])
                    if abs(bary[0] - 1 / 3) < 0.5 / m and abs(bary[1] - 1 / 3) < 0.5 / m:
                        continue
                    pt = bary @ P3
                    r2 = one(pt, normal_at(f, bary), t)
                    budget -= 1
                    refined += 1
                    if r2 is not None:
                        outC.append(r2[0])
                        outR.append(r2[1])
                        outA.append(r2[2])
    C = np.array(outC).reshape(-1, 3)
    return C, np.array(outR), np.array(outA), dict(
        samples=int(len(good)), refined_samples=refined, hidden=cnt['hidden'], no_ray=cnt['no_ray'],
        front_first=cnt['front_first'], spheres=int(len(outR)), smooth_faces=int(smooth_face.sum()))


# ----------------------------------------------------------------------------------------------
class _DSU:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        p = self.p
        while p[x] != x:
            p[x] = p[p[x]]
            x = p[x]
        return x

    def union(self, a, b):
        a, b = self.find(a), self.find(b)
        if a == b:
            return False
        self.p[a] = b
        return True


def thin_spheres(C, R, diag, scale, avg_frac, min_spacing):
    """Scale-axis style thinning (Giesen, Miklos, Pauly, Wormser 2009, single-ball version).

    Biggest sphere first.  Sphere j is absorbed by a kept sphere i when it lies inside i grown by `scale`:
    |ci - cj| + rj <= scale * ri, or when its centre is closer than the floor (min_spacing * diag).
    A kept sphere is moved to the mean centre (and mean radius) of the spheres within avg_frac * ri of it:
    the medial points of one cross-section scatter a little around the true axis; averaging calms that.
    Returns the new centres and radii."""
    order = np.argsort(-R)
    kd = KDTree(len(C))
    Vec = mathutils.Vector
    for i in range(len(C)):
        kd.insert(Vec(C[i]), i)
    kd.balance()
    alive = np.ones(len(C), bool)
    floor = min_spacing * diag
    outC, outR = [], []
    for i in order:
        if not alive[i]:
            continue
        ri = R[i]
        reach = max(scale * ri, floor)
        mem = []
        avg_r = avg_frac * ri
        for (co, j, d) in kd.find_range(Vec(C[i]), reach):
            if not alive[j]:
                continue
            if d + R[j] <= scale * ri or d <= floor:
                alive[j] = False
                if d <= avg_r:
                    mem.append(j)
        alive[i] = False
        if not mem:
            mem = [i]
        outC.append(C[mem].mean(0))
        outR.append(float(R[mem].mean()))
    return np.array(outC), np.array(outR)


class Checker:
    """Is the straight link between two spheres inside the volume, with clearance?"""

    def __init__(self, bvh, clear):
        self.near = bvh.find_nearest
        self.clear = clear

    def valid(self, c0, r0, c1, r1):
        L = float(np.linalg.norm(c1 - c0))
        rm = max(min(r0, r1), 1e-12)
        m = int(min(8, max(1, math.ceil(L / (0.75 * rm)))))
        Vec = mathutils.Vector
        for s in range(m):
            t = (s + 0.5) / m
            pt = c0 + (c1 - c0) * t
            rr = min(r0, r1)     # not the interpolated radius: a thin twig meets a fat trunk near its wall
            loc, nn_, fi, d = self.near(Vec(pt))
            if loc is None or d < self.clear * rr:
                return False
            # inside test by the sign against the nearest face normal (far from the surface, reliable)
            if (Vec(pt) - loc).dot(nn_) > 0.0:
                return False
        return True


class LooseChecker:
    """Inside-the-union test by rays against the FULL triangle set (before inside faces were removed).

    Used only to bridge pieces: where shells cross, the cleaned surface has ragged holes and the
    nearest-face sign is unreliable.  A point is inside when the first hit of one of 6 axis rays is a
    back face (a point outside every solid never sees a back face first)."""
    DIRS = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]

    def __init__(self, bvh_full):
        self.ray = bvh_full.ray_cast

    def inside(self, pt):
        Vec = mathutils.Vector
        o = Vec(pt)
        for d in self.DIRS:
            dv = Vec(d)
            loc, hn, fi, dist = self.ray(o, dv)
            if loc is not None and hn.dot(dv) > 0.0:
                return True
        return False

    def valid(self, c0, r0, c1, r1):
        L = float(np.linalg.norm(c1 - c0))
        m = int(min(12, max(2, math.ceil(L / (0.75 * max(min(r0, r1), 1e-12))))))
        for s in range(1, m):
            if not self.inside(c0 + (c1 - c0) * (s / m)):
                return False
        return True


def build_graph(C, R, bvh, diag, p, bvh_full=None):
    """Validated neighbour links, minimum spanning forest, bridging, loop closing.  Returns edges, extra info."""
    n = len(C)
    kd = KDTree(n)
    Vec = mathutils.Vector
    for i in range(n):
        kd.insert(Vec(C[i]), i)
    kd.balance()
    chk = Checker(bvh, p['link_clear'])
    loose = LooseChecker(bvh_full) if bvh_full is not None else None
    cand = {}
    for i in range(n):
        for (co, j, d) in kd.find_n(Vec(C[i]), 13):
            if j == i:
                continue
            key = (i, j) if i < j else (j, i)
            if key in cand:
                continue
            if d > 6.0 * (R[i] + R[j]) + 2.0 * p['min_spacing'] * diag:
                cand[key] = None
                continue
            cand[key] = d
    edges_ok = []
    for (i, j), d in cand.items():
        if d is None:
            continue
        if chk.valid(C[i], R[i], C[j], R[j]):
            edges_ok.append((d, i, j))
    # weight: length, a little cheaper where the spheres are thick (keeps the tree in the middle)
    rref = float(np.median(R)) if n else 1.0
    wl = sorted(((d * (1.0 + 0.5 * rref / max(0.5 * (R[i] + R[j]), 1e-12) * 0.0), i, j) for d, i, j in edges_ok))
    dsu = _DSU(n)
    tree = []
    nontree = []
    for w, i, j in wl:
        if dsu.union(i, j):
            tree.append((i, j))
        else:
            nontree.append((w, i, j))
    # bridging: connect pieces by the shortest valid link between any two nodes of different pieces
    bridges = 0
    for rnd in range(8):
        roots = {dsu.find(i) for i in range(n)}
        if len(roots) <= 1:
            break
        merged = False
        cands = []
        for i in range(n):
            ri = dsu.find(i)
            cnt = 0
            for (co, j, d) in kd.find_n(Vec(C[i]), 40):
                if dsu.find(j) != ri:
                    cands.append((d, i, j))
                    cnt += 1
                    if cnt >= 2:
                        break
        cands.sort()
        for d, i, j in cands:
            if dsu.find(i) == dsu.find(j):
                continue
            if d > 40.0 * max(R[i], R[j]) + 20 * p['min_spacing'] * diag:
                continue
            if chk.valid(C[i], R[i], C[j], R[j]) or (loose is not None and loose.valid(C[i], R[i], C[j], R[j])):
                dsu.union(i, j)
                tree.append((i, j))
                bridges += 1
                merged = True
        if not merged:
            break
    return tree, nontree, dict(links_valid=len(edges_ok), links_cand=len(cand), bridges=bridges)


def _tree_far(adj, C, a, b, need_len, need_len2):
    """True if the walk along the tree from a to b is longer than both limits (or b is not reached):
    only then does a link between two leaves close a real loop instead of a tiny triangle."""
    lim = max(need_len, need_len2)
    stack = [(a, -1, 0.0)]
    while stack:
        u, pr, L = stack.pop()
        if u == b:
            return L > lim
        for v in adj[u]:
            if v != pr:
                Ln = L + float(np.linalg.norm(C[u] - C[v]))
                if Ln <= lim:
                    stack.append((v, u, Ln))
    return True


def prune(C, R, edges, k, close_edges, close_loops=True):
    """Remove short leaf branches until none is left.

    A leaf branch runs from a leaf to the next node with 3+ links (the junction).  Its size is how far the leaf
    sphere reaches out of the junction sphere: |c_leaf - c_junction| + r_leaf - r_junction.  It goes when
    size < k * radius(junction).
    If every branch at a junction would go, the longest stays.  Isolated paths (no junction) are never cut.
    """
    n = len(C)
    adj = [set() for _ in range(n)]
    for i, j in edges:
        adj[i].add(j)
        adj[j].add(i)
    alive = np.ones(n, bool)
    removed = 0
    for rnd in range(200):
        cand = {}    # junction -> list of (size, path)
        branches = {}
        for leaf in range(n):
            if not alive[leaf] or len(adj[leaf]) != 1:
                continue
            path = [leaf]
            prev, cur, L = -1, leaf, 0.0
            junction = None
            while True:
                nxt = [x for x in adj[cur] if x != prev]
                if cur != leaf and len(adj[cur]) >= 3:
                    junction = cur
                    path.pop()
                    break
                if not nxt:
                    break
                prev = cur
                cur = nxt[0]
                L += float(np.linalg.norm(C[cur] - C[prev]))
                path.append(cur)
            if junction is None:
                continue
            # protrusion: how far the leaf sphere reaches out of the sphere at the junction (Euclid, not path length:
            # a noisy zig-zag path inside the body is long but sticks out nowhere)
            size = float(np.linalg.norm(C[leaf] - C[junction])) + R[leaf] - R[junction]
            branches.setdefault(junction, []).append((size, path))
        if not branches:
            break
        cut = []
        for j, lst in branches.items():
            small = [(s, pth) for s, pth in lst if s < k * R[j]]
            if not small:
                continue
            others = len(adj[j]) - len(lst)    # links of j that are not leaf branches
            if others == 0 and len(small) == len(lst):
                small.sort(key=lambda t: -t[0])
                small = small[1:]      # keep the longest
            cut.extend(pth for s, pth in small)
        if not cut:
            break
        for pth in cut:
            for v in pth:
                if not alive[v]:
                    continue
                alive[v] = False
                removed += 1
                for w in list(adj[v]):
                    adj[w].discard(v)
                adj[v].clear()
    # loop closing: a validated non-tree link between two leaves that are far apart along the tree
    closed = 0
    if close_loops:
        deg = np.array([len(a) for a in adj])
        for w, i, j in close_edges:
            if alive[i] and alive[j] and deg[i] == 1 and deg[j] == 1 \
                    and _tree_far(adj, C, i, j, 12.0 * w, 10.0 * max(R[i], R[j])):
                adj[i].add(j)
                adj[j].add(i)
                deg[i] += 1
                deg[j] += 1
                closed += 1
    new_edges = sorted({(min(i, j), max(i, j)) for i in range(n) if alive[i] for j in adj[i]})
    return new_edges, alive, dict(removed=removed, loops_closed=closed)


# ----------------------------------------------------------------------------------------------
def skeletonize(objects, **params):
    p = dict(DEFAULTS)
    p.update(params)
    st = {}
    t0 = time.perf_counter()
    V, F = gather(objects)
    lo, hi = V.min(0), V.max(0)
    diag = float(np.linalg.norm(hi - lo))
    bvh = BVHTree.FromPolygons([tuple(v) for v in V], [tuple(int(i) for i in f) for f in F], epsilon=0.0)
    # Several shells that overlap (one tube per branch, parts of a lamp): surface inside another shell is not
    # part of the outer surface and would give spheres between the shells.  Probe 1500 random faces; if more
    # than 1 % are inside something, classify every face and build the BVH from the outside faces only.
    rng = np.random.default_rng(p['seed'] + 7)
    probe = rng.choice(len(F), min(1500, len(F)), replace=False)
    frac = float(hidden_faces(V, F, bvh, diag, probe).mean())
    st['probe_hidden_fraction'] = frac
    bvh_full = None
    if frac > 0.01:
        bvh_full = bvh
        hid = hidden_faces(V, F, bvh, diag, np.arange(len(F)))
        st['faces_removed_inside'] = int(hid.sum())
        F = F[~hid]
        bvh = BVHTree.FromPolygons([tuple(v) for v in V], [tuple(int(i) for i in f) for f in F], epsilon=0.0)
    t1 = time.perf_counter()
    C, R, A, info = make_spheres(V, F, bvh, diag, p)
    t2 = time.perf_counter()
    st.update(info)
    angle, k = detail_params(p['detail'])
    keep = (A >= angle) & (R > 1e-9 * diag)
    st['after_angle'] = int(keep.sum())
    C, R = C[keep], R[keep]
    if len(C) == 0:
        return dict(name='', nodes=[], edges=[], stats=st)
    C, R = thin_spheres(C, R, diag, p['scale'], p['avg_frac'], p['min_spacing'])
    st['after_thin'] = int(len(C))
    tree, nontree, ginfo = build_graph(C, R, bvh, diag, p, bvh_full)
    st.update(ginfo)
    t3 = time.perf_counter()
    # loop-closing candidates: the shortest non-tree links first
    new_edges, alive, pinfo = prune(C, R, tree, k, nontree, p['close_loops'])
    # drop unused nodes
    idx = np.cumsum(alive) - 1
    used = np.nonzero(alive)[0]
    # nodes without any edge are removed too (isolated noise), unless that would leave nothing
    deg = np.zeros(len(C), int)
    for i, j in new_edges:
        deg[i] += 1
        deg[j] += 1
    used = np.array([i for i in used if deg[i] > 0], int)
    if len(used) == 0:
        used = np.nonzero(alive)[0][:1]
    remap = -np.ones(len(C), int)
    remap[used] = np.arange(len(used))
    out_nodes = [[float(C[i][0]), float(C[i][1]), float(C[i][2]), float(R[i])] for i in used]
    out_edges = [[int(remap[i]), int(remap[j])] for i, j in new_edges]
    t4 = time.perf_counter()
    st.update(pinfo)
    st['time_build_s'] = t1 - t0
    st['time_spheres_s'] = t2 - t1
    st['time_extract_s'] = t3 - t2
    st['time_prune_s'] = t4 - t3
    st['time_total_s'] = t4 - t0
    st['nodes'] = len(out_nodes)
    st['triangles'] = int(len(F))
    st['detail'] = p['detail']
    return dict(nodes=out_nodes, edges=out_edges, stats=st)
