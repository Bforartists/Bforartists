# SPDX-License-Identifier: GPL-2.0-or-later
"""skeleton_contract.py - centre lines of a mesh by mesh contraction (stage 1 method m3_contract, copied into the tool).

BFA-QR (stage 2) changes against the stage 1 file, all marked "# BFA-QR":
    * parameter `join` (default False here): the pieces that are not connected are NOT joined any more. The join
      without a distance limit (stage 1) tied unrelated objects together; graph.join_pieces now joins only
      pieces that touch or overlap. The stage 1 behaviour is join=True.
    * everything else is unchanged (the review of stage 1 measured this code).

Purpose
    skeletonize(objects, **params) -> dict   (centre-line graph of TRACK.md: "nodes" [x,y,z,radius], "edges")
    Several mesh objects are treated as one shape. World space (object matrix applied), metres.
    Runs inside Bforartists with bpy + numpy only (no scipy). run_all.py, run_stability.py and
    draw.py in this folder call it; FINDINGS.md records the results.

Idea followed (published): Au, Tai, Chu, Cohen-Or, Lee, "Skeleton Extraction by Mesh Contraction",
    SIGGRAPH 2008. Steps: (1) contract the mesh by repeatedly solving the least-squares system
    [WL*L ; WH] V' = [0 ; WH*V] (L = cotangent Laplacian, WL grows each step, WH holds vertices that
    have already shrunk); (2) collapse edges of the contracted mesh, shortest first, until no face is
    left; (3) every original vertex maps to the graph node it collapsed into. Licence: published
    paper, no code used; whether the method is patented: not checked.
    The sparse solve is a matrix-free Jacobi-preconditioned conjugate gradient written with
    numpy.bincount (no scipy). The pruning step ("Detail") and the joining of separate pieces are
    our own simple rules.

Connection to the other files
    Imports only bpy/numpy. Returns extra keys "vertex_node" (numpy int array, one node id per
    welded input vertex), "timing" (seconds per step) and "info" (counters); callers strip them
    before writing JSON.

Invariants / limits
    * The input connectivity is used as it is (after welding vertices closer than 1e-6 of the box
      diagonal): split vertices that are not welded make separate pieces.
    * Separate pieces (shells, objects) contract separately and are joined afterwards by their
      closest distance (join_pieces). No voxel remesh is used.
    * Everything is scaled to a box diagonal of 1 inside, so parameters are scale free.
    * Pure Python edge collapse (heap + sets) is the slow part for big meshes; a C++ port is not
      limited by it.
"""
import time
import heapq
import math
import numpy as np

DEFAULTS = dict(
    detail=0.6,        # 0 = few branches (strong pruning) .. 1 = keep nearly everything
    max_iter=40,       # contraction steps
    sl=2.0,            # growth of the contraction weight WL per step
    prune_radius=1,    # radius used by the pruning: 0 mean distance of mapped vertices, 1 distance to the nearest vertex, 2 the larger
    prune_scale=1.0,   # multiplies the pruning threshold (calibrates the radius choice)
    recentre=1,        # node = mean of its original vertices (1) or the contracted position (0)
    squared=0,         # 1: Au et al. system (WL L)^T (WL L) + WH^2; 0: implicit mean-curvature step
    wl0=1e-2,          # initial WL
    wl_max=10.0,       # cap of WL
    wh_max=1e8,        # cap of the squared hold weight WH^2
    wh_pow=2.0,        # WH^2 = (start area / area)^wh_pow of the one-ring
    area_stop=1e-2,    # stop when total area is below this fraction of the start area
    cg_iter=60,        # conjugate gradient iterations per step
    cg_tol=1e-5,
    spacing=0.6,       # node spacing after collapse, in local radii
    min_spacing=0.003,  # ... but not below this fraction of the box diagonal
    join=False,        # BFA-QR: join separate pieces here (stage 1) or leave it to graph.join_pieces (tool)
)


# ----------------------------------------------------------------------------------------------
# 1. input
# ----------------------------------------------------------------------------------------------
def _gather(objects):
    """world-space vertices (float64) and triangles of all objects, concatenated."""
    import bpy
    try:
        dg = bpy.context.evaluated_depsgraph_get()
    except Exception:
        dg = None
    Vs, Fs, off = [], [], 0
    for ob in objects:
        if dg is not None:
            ev = ob.evaluated_get(dg)
            me = ev.to_mesh()
        else:
            ev, me = ob, ob.data
        me.calc_loop_triangles()
        nv = len(me.vertices)
        co = np.empty(nv * 3, np.float32)
        me.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3).astype(np.float64)
        M = np.array(ob.matrix_world, np.float64)
        co = co @ M[:3, :3].T + M[:3, 3]
        nt = len(me.loop_triangles)
        tri = np.empty(nt * 3, np.int32)
        me.loop_triangles.foreach_get('vertices', tri)
        Vs.append(co)
        Fs.append(tri.reshape(-1, 3).astype(np.int64) + off)
        off += nv
        if dg is not None:
            ev.to_mesh_clear()
    return np.vstack(Vs), np.vstack(Fs)


def _weld(V, F, tol):
    """merge vertices closer than tol (grid hash), drop degenerate and unused ones."""
    key = np.round(V / tol).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    F = inv[F]
    ok = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])
    F = F[ok]
    used = np.unique(F)
    remap = -np.ones(len(first), np.int64)
    remap[used] = np.arange(len(used))
    Vw = V[first][used]
    return Vw, remap[F], remap[inv]     # last: input vertex -> welded vertex (-1 if unused)


# ----------------------------------------------------------------------------------------------
# 2. contraction
# ----------------------------------------------------------------------------------------------
class _Mesh:
    """fixed connectivity (unique edges, face-corner -> edge index), recomputed weights per step."""

    def __init__(self, F, n):
        self.F, self.n = F, n
        # edge (i,j) opposite to corner k of every face: corner 0 -> (1,2), 1 -> (2,0), 2 -> (0,1)
        a = np.stack([F[:, 1], F[:, 2], F[:, 0]], 1).reshape(-1)
        b = np.stack([F[:, 2], F[:, 0], F[:, 1]], 1).reshape(-1)
        lo, hi = np.minimum(a, b), np.maximum(a, b)
        key = lo * n + hi
        ukey, self.inv = np.unique(key, return_inverse=True)
        self.inv = self.inv.reshape(-1)
        self.I, self.J = ukey // n, ukey % n

    def cot_weights(self, X):
        """cotangent weight per unique edge, clamped to [1e-3, 100] (negative or huge values make the
        system unstable on the sliver triangles that contraction produces)."""
        F = self.F
        P0, P1, P2 = X[F[:, 0]], X[F[:, 1]], X[F[:, 2]]
        e0, e1, e2 = P2 - P1, P0 - P2, P1 - P0       # edges opposite corner 0,1,2
        cr = np.linalg.norm(np.cross(e1, e2), axis=1) + 1e-30
        c0 = -(e1 * e2).sum(1) / cr                  # cot of the angle at corner 0
        c1 = -(e2 * e0).sum(1) / cr
        c2 = -(e0 * e1).sum(1) / cr
        w = np.stack([c0, c1, c2], 1).reshape(-1) * 0.5
        we = np.bincount(self.inv, weights=w, minlength=len(self.I))
        return np.clip(we, 1e-3, 100.0), cr * 0.5

    def one_ring_area(self, X):
        F = self.F
        cr = np.linalg.norm(np.cross(X[F[:, 1]] - X[F[:, 0]], X[F[:, 2]] - X[F[:, 0]]), axis=1) * 0.5
        a = np.zeros(self.n)
        for c in range(3):
            a += np.bincount(F[:, c], weights=cr, minlength=self.n)
        return a / 3.0, cr.sum()


def _apply_L(X, I, J, w, n):
    """(L X)_i = sum_j w_ij (X_j - X_i). L is symmetric."""
    D = (X[J] - X[I]) * w[:, None]
    out = np.empty_like(X)
    for c in range(3):
        out[:, c] = np.bincount(I, D[:, c], n) - np.bincount(J, D[:, c], n)
    return out


def contract(V, F, p, log=None):
    """Au et al. contraction. V (n,3) scaled to box diagonal 1. Returns contracted positions, steps."""
    n = len(V)
    M = _Mesh(F, n)
    X = V.copy()
    A0i, A0 = M.one_ring_area(X)
    wl = p['wl0']
    steps = 0
    cg_total = 0
    for it in range(p['max_iter']):
        w, _ = M.cot_weights(X)
        Ai, At = M.one_ring_area(X)
        # hold weight: grows where the one-ring has shrunk, so tips that are already thin stay put
        wh2 = np.clip((A0i / np.maximum(Ai, 1e-30)) ** p['wh_pow'], 1.0, p['wh_max'])
        wl2 = wl * wl if p['squared'] else wl   # squared: Au et al. (L L); first power: implicit mean-curvature step
        I, J = M.I, M.J
        # Jacobi preconditioner: diag(L L) = S_i^2 + sum_j w_ij^2, S_i = sum_j w_ij
        S = np.bincount(I, w, n) + np.bincount(J, w, n)
        S2 = np.bincount(I, w * w, n) + np.bincount(J, w * w, n)
        diag = (wl2 * (S * S + S2) if p['squared'] else wl2 * S) + wh2   # diag of L L is S_i^2 + sum w^2, of -L is S_i

        def Aop(Y):
            if p['squared']:
                return wl2 * _apply_L(_apply_L(Y, I, J, w, n), I, J, w, n) + wh2[:, None] * Y
            return -wl2 * _apply_L(Y, I, J, w, n) + wh2[:, None] * Y
        B = wh2[:, None] * X
        Y = X.copy()
        R = B - Aop(Y)
        Z = R / diag[:, None]
        Pd = Z.copy()
        rz = (R * Z).sum(0)
        bn = np.linalg.norm(B) + 1e-30
        k = 0
        for k in range(p['cg_iter']):
            Ap = Aop(Pd)
            alpha = rz / np.maximum((Pd * Ap).sum(0), 1e-300)
            Y += alpha * Pd
            R -= alpha * Ap
            if np.linalg.norm(R) / bn < p['cg_tol']:
                break
            Z = R / diag[:, None]
            rz2 = (R * Z).sum(0)
            Pd = Z + (rz2 / np.maximum(rz, 1e-300)) * Pd
            rz = rz2
        cg_total += k + 1
        X = Y
        wl = min(wl * p['sl'], p['wl_max'])   # capped, otherwise nothing can hold the thin parts any more
        steps = it + 1
        _, At2 = M.one_ring_area(X)
        if log is not None:
            log.append((it, float(At2 / A0), k + 1))
        if At2 / A0 < p['area_stop']:
            break
    return X, steps, cg_total


# ----------------------------------------------------------------------------------------------
# 3. edge collapse to a graph
# ----------------------------------------------------------------------------------------------
class _Collapser:
    """Edge collapse on a face/edge structure with lazy heap. A node's position is the mean of the
    contracted positions of the vertices it holds. Union-find gives vertex -> node."""

    def __init__(self, X, F):
        n = len(X)
        self.n = n
        self.x = X[:, 0].tolist()
        self.y = X[:, 1].tolist()
        self.z = X[:, 2].tolist()
        self.cnt = [1] * n
        self.alive = [True] * n
        self.ver = [0] * n
        self.parent = list(range(n))
        self.faces = F.tolist()
        self.vf = [set() for _ in range(n)]
        self.adj = [set() for _ in range(n)]
        for fi, (a, b, c) in enumerate(self.faces):
            self.vf[a].add(fi)
            self.vf[b].add(fi)
            self.vf[c].add(fi)
            self.adj[a].update((b, c))
            self.adj[b].update((a, c))
            self.adj[c].update((a, b))
        self.nfaces = len(self.faces)
        self.face_alive = [True] * len(self.faces)

    def length(self, a, b):
        return math.sqrt((self.x[a] - self.x[b]) ** 2 + (self.y[a] - self.y[b]) ** 2 + (self.z[a] - self.z[b]) ** 2)

    def collapse(self, a, b):
        """merge node b into node a."""
        ca, cb = self.cnt[a], self.cnt[b]
        t = ca + cb
        self.x[a] = (self.x[a] * ca + self.x[b] * cb) / t
        self.y[a] = (self.y[a] * ca + self.y[b] * cb) / t
        self.z[a] = (self.z[a] * ca + self.z[b] * cb) / t
        self.cnt[a] = t
        self.alive[b] = False
        self.parent[b] = a
        self.ver[a] += 1
        vf, faces = self.vf, self.faces
        for f in list(vf[b]):
            tri = faces[f]
            if a in tri:
                for v in tri:
                    vf[v].discard(f)
                self.face_alive[f] = False
                self.nfaces -= 1
            else:
                faces[f] = [a if v == b else v for v in tri]
                vf[a].add(f)
        vf[b] = set()
        adj = self.adj
        adj[a].discard(b)
        for nb in adj[b]:
            if nb != a:
                adj[nb].discard(b)
                adj[nb].add(a)
                adj[a].add(nb)
        adj[b] = set()

    def run_faces(self):
        """phase 1: collapse the shortest edge that lies in a face until no face is left."""
        heap = []
        adj, vf = self.adj, self.vf
        for a in range(self.n):
            for b in adj[a]:
                if a < b:
                    heap.append((self.length(a, b), a, b, 0, 0))
        heapq.heapify(heap)
        ver = self.ver
        pushes = 0
        while heap and self.nfaces > 0:
            L, a, b, va, vb = heapq.heappop(heap)
            if not (self.alive[a] and self.alive[b]) or ver[a] != va or ver[b] != vb:
                continue
            if not (vf[a] & vf[b]):
                continue            # edge no longer in a face; it stays a skeleton edge
            self.collapse(a, b)
            for nb in adj[a]:
                if vf[a] & vf[nb]:
                    heapq.heappush(heap, (self.length(a, nb), a, nb, ver[a], ver[nb]))
                    pushes += 1

    def run_short(self, rad):
        """phase 2: collapse every edge shorter than spacing * mean radius (rad: callable node -> r)."""
        heap = []
        adj = self.adj
        ver = self.ver
        for a in range(self.n):
            if self.alive[a]:
                for b in adj[a]:
                    if a < b:
                        heap.append((self.length(a, b) / max(rad(a) + rad(b), 1e-12), a, b, ver[a], ver[b]))
        heapq.heapify(heap)
        while heap:
            s, a, b, va, vb = heapq.heappop(heap)
            if not (self.alive[a] and self.alive[b]) or ver[a] != va or ver[b] != vb:
                continue
            if s >= self.limit:
                break
            self.collapse(a, b)
            for nb in adj[a]:
                heapq.heappush(heap, (self.length(a, nb) / max(rad(a) + rad(nb), 1e-12), a, nb, ver[a], ver[nb]))

    def roots(self):
        par = self.parent
        out = list(range(self.n))
        for i in range(self.n):
            r = i
            while par[r] != r:
                r = par[r]
            j = i
            while par[j] != r:
                par[j], j = r, par[j]
            out[i] = r
        return np.array(out)


def _node_radii(P_nodes, root_of_vertex, Vorig, node_index, nn):
    """mean distance from the original vertices mapped to a node to the node position."""
    ni = node_index[root_of_vertex]
    d = np.linalg.norm(Vorig - P_nodes[ni], axis=1)
    cnt = np.bincount(ni, minlength=nn)
    return np.bincount(ni, weights=d, minlength=nn) / np.maximum(cnt, 1), ni


# ----------------------------------------------------------------------------------------------
# 4. pruning (the "Detail" setting), joining pieces
# ----------------------------------------------------------------------------------------------
def spur_candidates(P, R, adj):
    """every end branch as (ratio, end node, path end->junction). ratio = (branch length + radius of its end)
    / mean radius of the junction and its other neighbours. Bare chains (no junction) are skipped."""
    out = []
    for l in range(len(adj)):
        if len(adj[l]) != 1:
            continue
        path, prev, cur, L = [l], -1, l, 0.0
        junction = None
        while True:
            nxt = [x for x in adj[cur] if x != prev]
            if cur != l and len(adj[cur]) != 2:
                junction = cur if len(adj[cur]) >= 3 else None
                break
            if not nxt:
                break
            n1 = nxt[0]
            L += float(np.linalg.norm(P[n1] - P[cur]))
            prev, cur = cur, n1
            path.append(cur)
            if len(path) > len(adj):
                break
        if junction is None:
            continue
        others = [x for x in adj[junction] if x != path[-2]]
        rref = max([R[junction]] + [R[x] for x in others])   # max: sibling stubs of a blob hub must not lower the reference
        out.append(((L + R[l]) / max(rref, 1e-12), l, path))
    return out


def prune_spurs(P, R, adj, k):
    """Remove end branches whose ratio (see spur_candidates) is below k: they do not stick out of the
    branch they sit on by more than k of its radii. Weakest first; a junction keeps at least two
    branches. adj: list of sets (modified in place). Returns number of removed nodes."""
    removed = 0
    while True:
        cands = [c for c in spur_candidates(P, R, adj) if c[0] < k]
        if not cands:
            return removed
        cands.sort(key=lambda c: c[0])
        did = False
        for ratio, l, path in cands:
            j = path[-1]
            if len(adj[j]) < 3 or len(adj[l]) != 1 or any(len(adj[q]) > 2 for q in path[:-1]):
                continue
            for q in path[:-1]:
                for nb in list(adj[q]):
                    adj[nb].discard(q)
                adj[q] = set()
                removed += 1
            did = True
        if not did:
            return removed


def inscribed_radius(P, V):
    """distance from every node to the nearest original vertex (a slight over-estimate of the distance to
    the surface, by at most the vertex spacing). Used by the pruning, because the radius from the mean
    distance of mapped vertices is unreliable for nodes that hold only a few vertices (hubs of blobs)."""
    P = np.asarray(P)
    out = np.empty(len(P))
    v2 = (V * V).sum(1)
    for s0 in range(0, len(P), 128):
        Q = P[s0:s0 + 128]
        d2 = (Q * Q).sum(1)[:, None] + v2[None, :] - 2.0 * (Q @ V.T)
        out[s0:s0 + 128] = np.sqrt(np.maximum(d2.min(1), 0.0))
    return out


def _components(adj):
    n = len(adj)
    comp = -np.ones(n, int)
    c = 0
    for s in range(n):
        if comp[s] >= 0 or not adj[s]:
            continue        # nodes without edges are removed nodes (or lone points): not a piece
        stack = [s]
        comp[s] = c
        while stack:
            u = stack.pop()
            for v in adj[u]:
                if comp[v] < 0:
                    comp[v] = c
                    stack.append(v)
        c += 1
    return comp, c


def join_pieces(P, R, adj):
    """Join separate pieces into one tree/graph. Repeatedly: the closest pair (node of one piece,
    point on a segment of the main piece) is connected, splitting the segment when the closest
    point is inside it. P, R are python lists (extended). Returns number of joins."""
    joins = 0
    while True:
        comp, nc = _components(adj)
        if nc <= 1:
            return joins
        sizes = np.bincount(comp[comp >= 0], minlength=nc)
        main = int(np.argmax(sizes))
        Pa = np.array(P)
        inmain = comp == main
        # only nodes that belong to a piece (comp >= 0); removed nodes have comp -1
        segs = [(a, b) for a in range(len(adj)) if inmain[a] for b in adj[a] if a < b]
        mnodes = np.where(inmain)[0]
        others = np.where((~inmain) & (comp >= 0))[0]
        best = (1e30, None)
        # (a) nodes of other pieces against segments of the main piece
        if segs:
            SA = Pa[[s[0] for s in segs]]
            SB = Pa[[s[1] for s in segs]]
            AB = SB - SA
            L2 = np.maximum((AB ** 2).sum(1), 1e-30)
            for s0 in range(0, len(others), 256):
                Q = Pa[others[s0:s0 + 256]]
                t = np.clip(((Q[:, None, :] - SA[None]) * AB[None]).sum(2) / L2[None], 0, 1)
                C = SA[None] + t[..., None] * AB[None]
                d = np.linalg.norm(Q[:, None, :] - C, axis=2)
                i, j = np.unravel_index(np.argmin(d), d.shape)
                if d[i, j] < best[0]:
                    best = (d[i, j], ('seg', int(others[s0 + i]), segs[j], float(t[i, j])))
        # (b) nodes of the main piece against nodes of others (covers isolated nodes / segments of others)
        Mq = Pa[mnodes]
        Pn = Pa[others]
        for s0 in range(0, len(mnodes), 512):
            d = np.linalg.norm(Mq[s0:s0 + 512, None, :] - Pn[None], axis=2)
            i, j = np.unravel_index(np.argmin(d), d.shape)
            if d[i, j] < best[0]:
                best = (d[i, j], ('node', int(others[j]), int(mnodes[s0 + i]), 0.0))
        d, how = best
        if how[0] == 'node':
            _, q, m, _t = how
            adj[q].add(m)
            adj[m].add(q)
        else:
            _, q, (a, b), t = how
            if t <= 1e-6:
                m = a
            elif t >= 1 - 1e-6:
                m = b
            else:
                m = len(P)
                P.append(list(Pa[a] + (Pa[b] - Pa[a]) * t))
                R.append(R[a] + (R[b] - R[a]) * t)
                adj.append(set())
                adj[a].discard(b)
                adj[b].discard(a)
                for x in (a, b):
                    adj[x].add(m)
                    adj[m].add(x)
            adj[q].add(m)
            adj[m].add(q)
        joins += 1


# ----------------------------------------------------------------------------------------------
# 5. the entry point
# ----------------------------------------------------------------------------------------------
def skeletonize_arrays(V, F, **params):
    """same as skeletonize() but from world-space arrays V (n,3), F (m,3); used by the tests."""
    p = dict(DEFAULTS)
    p.update(params)
    T = {}
    t0 = time.perf_counter()
    lo, hi = V.min(0), V.max(0)
    diag = float(np.linalg.norm(hi - lo))
    c0 = (lo + hi) / 2
    Vw, Fw, vmap = _weld(V, F, 1e-6 * diag)
    Vn = (Vw - c0) / diag
    nv = len(Vn)
    T['build'] = time.perf_counter() - t0

    t0 = time.perf_counter()
    log = []
    X, steps, cg_total = contract(Vn, Fw, p, log)
    T['contract'] = time.perf_counter() - t0

    t0 = time.perf_counter()
    C = _Collapser(X, Fw)
    C.run_faces()
    # vertex weights for centring: one-ring area of the ORIGINAL mesh, so dense and sparse regions count alike
    Wv, _a = _Mesh(Fw, nv).one_ring_area(Vn)
    Wv = np.maximum(Wv, 1e-30)

    def snapshot():
        root = C.roots()
        alive = np.where(np.array(C.alive))[0]
        nn = len(alive)
        node_index = -np.ones(nv, int)
        node_index[alive] = np.arange(nn)
        ni = node_index[root]
        if p['recentre']:
            # node = area-weighted mean of the ORIGINAL vertices that collapsed into it. The contraction
            # shortens limbs at their tips; the mean of the cross-section ring is the true centre again.
            sw = np.bincount(ni, weights=Wv, minlength=nn)
            Pn = np.stack([np.bincount(ni, weights=Wv * Vn[:, c], minlength=nn) / np.maximum(sw, 1e-30) for c in range(3)], 1)
        else:
            Pn = np.stack([np.array(C.x)[alive], np.array(C.y)[alive], np.array(C.z)[alive]], 1)
        d = np.linalg.norm(Vn - Pn[ni], axis=1)
        Rn = np.bincount(ni, weights=Wv * d, minlength=nn) / np.maximum(np.bincount(ni, weights=Wv, minlength=nn), 1e-30)
        return alive, node_index, ni, Pn, Rn

    alive, node_index, vnode, Pn, Rn = snapshot()
    nodes_after_faces = len(alive)
    # phase 2: thin out nodes closer than spacing * radius
    for k, a in enumerate(alive):
        a = int(a)
        C.x[a], C.y[a], C.z[a] = Pn[k]
    rad = {int(a): float(Rn[i]) for i, a in enumerate(alive)}
    floor = p['min_spacing']

    def rfun(a):
        return max(rad[a], floor / max(p['spacing'], 1e-9))
    C.limit = p['spacing'] / 2.0   # heap key is length / (r_a + r_b)
    orig_collapse = C.collapse

    def collapse_r(a, b):
        ca, cb = max(C.cnt[a], 1), max(C.cnt[b], 1)
        rad[a] = (rad[a] * ca + rad[b] * cb) / (ca + cb)
        orig_collapse(a, b)
    C.collapse = collapse_r
    C.run_short(rfun)
    alive, node_index, vnode, Pn, Rn = snapshot()
    nn = len(alive)
    adj = [set(int(node_index[b]) for b in C.adj[int(a)]) for a in alive]
    T['extract'] = time.perf_counter() - t0

    t0 = time.perf_counter()
    Plist, Rlist = Pn.tolist(), Rn.tolist()
    Pn_a = Pn
    # tiny cycles left over (contracted ring that was not collapsed) are handled by the short collapse above
    kprune = prune_k(p['detail']) * p['prune_scale']
    Rin = inscribed_radius(Pn_a, Vn)
    if p['prune_radius'] == 0:
        Rin = Rn                      # mean distance of the mapped vertices
    elif p['prune_radius'] == 2:
        Rin = np.maximum(Rn, Rin)
    ratios = sorted(round(c[0], 2) for c in spur_candidates(Pn_a, Rin, adj))
    removed = prune_spurs(Pn_a, Rin, adj, kprune)
    joins = join_pieces(Plist, Rlist, adj) if p['join'] else 0   # BFA-QR: optional, see header
    # compact: drop isolated removed nodes
    keep = [i for i in range(len(adj)) if adj[i]]
    if not keep:
        keep = list(range(len(adj)))
    newid = {o: i for i, o in enumerate(keep)}
    Pa = np.array(Plist)[keep]
    Ra = np.array(Rlist)[keep]
    edges = sorted({(min(newid[a], newid[b]), max(newid[a], newid[b])) for a in keep for b in adj[a] if a != b})
    T['prune_join'] = time.perf_counter() - t0
    # back to metres
    Pw = Pa * diag + c0
    out_nodes = [[float(Pw[i, 0]), float(Pw[i, 1]), float(Pw[i, 2]), float(Ra[i] * diag)] for i in range(len(Pw))]
    # vertex -> node map (ids of the FINAL nodes). Vertices whose node was pruned go to the nearest kept node.
    mp = np.array([newid.get(i, -1) for i in range(len(Plist))] + [-1])
    vm = mp[vnode]
    lost = np.where(vm < 0)[0]
    if len(lost):
        for s0 in range(0, len(lost), 2048):
            idx = lost[s0:s0 + 2048]
            d2 = ((Vn[idx, None, :] - Pa[None]) ** 2).sum(2)
            vm[idx] = d2.argmin(1)
    vn = np.where(vmap >= 0, vm[np.maximum(vmap, 0)], -1)
    T['total'] = sum(T.values())
    return {
        'nodes': out_nodes, 'edges': [list(e) for e in edges],
        'vertex_node': vn, 'timing': T,
        'info': {'vertices': nv, 'triangles': int(len(Fw)), 'contract_steps': steps, 'cg_total': cg_total,
                 'nodes_after_faces': nodes_after_faces, 'nodes_before_prune': nn, 'removed_by_prune': removed,
                 'joins': joins, 'spur_ratios': ratios, 'area_log': log[-1] if log else None, 'nodes_final': len(out_nodes)},
    }


def prune_k(detail):
    """Detail 0..1 -> spur threshold in local radii: 8 * (1 - detail)^1.2. 0 -> 8 (only long limbs stay),
    0.5 -> 3.5, 0.8 -> 1.2, 1 -> 0 (nothing pruned). Chosen by looking at the ratios of the test meshes
    (octopus eyes 2.2-3.4 vs arms 11; glove cuff forks 2.3-2.6 vs fingers 3.9-5.9)."""
    d = min(max(detail, 0.0), 1.0)
    return 8.0 * (1.0 - d) ** 1.2


def skeletonize(objects, **params):
    V, F = _gather(objects)
    return skeletonize_arrays(V, F, **params)
