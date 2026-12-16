# SPDX-License-Identifier: GPL-2.0-or-later
"""skeleton_voxel.py - centre lines by voxel thinning (stage 1 method m1_voxel, copied unchanged into the tool; call it with bridge=0 so graph.join_pieces decides what is joined).

Purpose
    skeletonize(objects, **params) -> centre-line graph {"nodes": [[x, y, z, r], ...], "edges": [[i, j], ...]}
    in world space, metres (format of TRACK.md).  Several objects are one shape.  Runs inside Bforartists with
    only bpy, numpy, mathutils (BVHTree).  No scipy.

How it works (steps, timed separately in the result under "meta"."timing")
    BUILD STRUCTURE
      1. gather   : evaluated meshes -> world-space triangles; shells (connected pieces) and open/closed per shell.
      2. size     : voxel size h from the measured thickness (inward rays from surface samples, thin 1st percentile
                    / thin_div), raised if the mesh volume would need more than `budget` voxels.
      3. fill     : inside voxels by ray parity in voxel columns, per shell; a closed shell uses one axis, an open
                    shell uses the majority of the three axes; the shells are united (so overlapping and open shells
                    still make one solid).  Sparse: only runs of inside voxels are ever stored.
      4. tiles    : the inside voxels go into 16^3 tiles (dense bytes inside a tile, a small index over tiles), so a
                    4 m tree at 2 mm needs the memory of the tree, not of its bounding box.
      5. distance : layer-by-layer distance to the outside (6-neighbour steps).  Used only as removal ORDER.
    EXTRACT
      6. thin     : topology-preserving thinning.  Voxels are removed layer by layer (thin layers first); inside a layer
                    only "simple" voxels (removal keeps 26-connected object and 6-connected background, Bertrand and
                    Malandain test) that are not curve end points (fewer than 2 neighbours) are removed.  Voxels are
                    removed in 8 parity classes of (x,y,z) so that two removed voxels are never neighbours: this makes
                    the parallel removal equal to a sequential one, so topology is kept by construction.  The simple
                    test is a table over the 26-neighbour bit pattern, filled on demand (few thousand distinct patterns).
      7. graph    : skeleton voxels -> graph on 26-neighbours, triangles removed (longest edge of each triangle).
    PRUNE ("Detail")
      8. radius   : distance from every skeleton voxel to the mesh surface (BVH nearest point, exact, so the radius
                    does not depend on the voxel size).
      9. prune    : repeatedly remove terminal branches whose protrusion  p = length + radius_at_tip - radius_at_junction
                    is smaller than tau * radius_at_junction.  tau comes from Detail (0 = fewest, 1 = most):
                    tau = 2.0 * (0.05/2.0) ** detail.  (the sphere that sits at the junction already covers a bump
                    of that height, so the branch is not a limb.)  At a junction the longest branch is never removed
                    when all its siblings are removed.
     10. finish   : tiny components dropped, gaps between pieces bridged (shortest link, only if the gap is small
                    against the radii), chains smoothed, radius recomputed, every k-th node kept.

Published ideas followed (from memory, no code copied): topology-preserving thinning with simple points
(Bertrand and Malandain 1994, "A new characterization of three-dimensional simple points"; Saha, Chaudhuri;
Palagyi and Kuba directional parity-style sub-iterations in spirit), distance-ordered removal (Pudney 1998,
Bertrand 1995 "ultimate" style), spur pruning by branch length against local radius (common practice in medial axis
pruning, Attali / Giblin "lambda-medial axis" idea).  Licence situation: not checked (all are old, textbook level,
no patents known to the author).

Limits: sheets (ribbon, palm) are thinned to curves that end about one half-width before the sheet end; very thin
features need a small voxel (memory and time); needs closed or mostly closed shells; Python speed only.
"""
import time
import math
import numpy as np

try:
    import bpy
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
except ImportError:      # allows importing the numpy parts outside Bforartists (tests)
    bpy = None

TS = 16                  # tile size in voxels (power of two)
TSH = 4                  # log2(TS)

# ------------------------------------------------------------------------------------------------
# 26 neighbour offsets in a fixed order; bit k of a neighbour pattern = voxel at OFFS[k] is inside.
OFFS = np.array([(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1) if (i, j, k) != (0, 0, 0)],
                dtype=np.int32)
_CHEB = np.abs(OFFS[:, None, :] - OFFS[None, :, :]).max(2)
_L1 = np.abs(OFFS[:, None, :] - OFFS[None, :, :]).sum(2)
ADJ26 = (_CHEB == 1)                       # cells adjacent in 26-connectivity (distinct, Chebyshev 1)
ADJ6 = (_L1 == 1)                          # cells adjacent in 6-connectivity
IS18 = (np.abs(OFFS).sum(1) <= 2)          # N18 cells (no corner cells)
IS6 = (np.abs(OFFS).sum(1) == 1)           # the six face neighbours
FACE_IDX = np.flatnonzero(IS6)


def _components(B, adj):
    """label propagation inside small neighbourhoods. B: (n,26) bool cells in the set, adj: (26,26) bool.
    Returns labels (n,26) int (label = smallest cell index of the component, 99 outside the set)."""
    n = B.shape[0]
    idx = np.arange(26)
    L = np.where(B, idx[None, :], 99).astype(np.int16)
    for _ in range(26):
        M = np.where(adj[None, :, :] & B[:, None, :], L[:, None, :], 99).min(2)
        new = np.where(B, np.minimum(L, M), 99).astype(np.int16)
        if (new == L).all():
            break
        L = new
    return L


def _eval_patterns(codes):
    """for 26-bit patterns: is the centre voxel deletable (simple point and at least 2 object neighbours)?"""
    out = np.zeros(len(codes), bool)
    for s in range(0, len(codes), 8000):
        c = codes[s:s + 8000]
        B = ((c[:, None] >> np.arange(26)[None, :]) & 1).astype(bool)
        pop = B.sum(1)
        L = _components(B, ADJ26)
        ncomp = (B & (L == np.arange(26)[None, :])).sum(1)
        G = (~B) & IS18[None, :]                       # background cells of N18
        L6 = _components(G, ADJ6)
        lab = np.sort(L6[:, FACE_IDX], axis=1)         # labels of background face cells (99 if object)
        ncomp_bg = (lab[:, 0] < 99).astype(int) + ((lab[:, 1:] != lab[:, :-1]) & (lab[:, 1:] < 99)).sum(1)
        out[s:s + 8000] = (ncomp == 1) & (ncomp_bg == 1) & (pop >= 2)
    return out


class PatternCache:
    """sorted array cache: 26-bit pattern -> deletable. Filled on demand."""

    def __init__(self):
        self.codes = np.zeros(0, np.int64)
        self.vals = np.zeros(0, bool)
        self.evals = 0

    def lookup(self, codes):
        uniq, inv = np.unique(codes, return_inverse=True)
        pos = np.searchsorted(self.codes, uniq)
        pos_c = np.minimum(pos, max(len(self.codes) - 1, 0))
        known = (len(self.codes) > 0) & (self.codes[pos_c] == uniq) if len(self.codes) else np.zeros(len(uniq), bool)
        if not known.all():
            new = uniq[~known]
            v = _eval_patterns(new)
            self.evals += len(new)
            allc = np.concatenate([self.codes, new])
            allv = np.concatenate([self.vals, v])
            o = np.argsort(allc)
            self.codes, self.vals = allc[o], allv[o]
            pos = np.searchsorted(self.codes, uniq)
        return self.vals[pos][inv]


# ------------------------------------------------------------------------------------------------
class Tiles:
    """sparse voxel storage: 16^3 byte tiles, a dense index over tiles. Coordinates are int, all >= 0.
    The last tile (index ntiles) is an always-empty dummy, so a lookup in a missing tile needs no branch."""

    def __init__(self, coords):
        c = coords.astype(np.int64)
        self.shift = np.array([TS, TS, TS], np.int64) - c.min(0)      # one empty tile of margin on the low side
        c = c + self.shift
        dims = (c.max(0) >> TSH) + 2
        self.dims = dims
        tk = ((c[:, 0] >> TSH) * dims[1] + (c[:, 1] >> TSH)) * dims[2] + (c[:, 2] >> TSH)
        ut = np.unique(tk)
        self.ntiles = len(ut)
        self.tidx = np.full(int(dims[0] * dims[1] * dims[2]), self.ntiles, np.int32)
        self.tidx[ut] = np.arange(self.ntiles, dtype=np.int32)
        self.tidx = self.tidx.reshape(dims[0], dims[1], dims[2])
        n = (self.ntiles + 1) * TS ** 3
        self.occ = np.zeros(n, np.uint8)
        self.dt = np.zeros(n, np.int16)
        self.c = c.astype(np.int32)                  # shifted coordinates of all inside voxels
        self.occ[self.flat(self.c)] = 1

    def flat(self, c):
        t = self.tidx[c[:, 0] >> TSH, c[:, 1] >> TSH, c[:, 2] >> TSH].astype(np.int64)
        return (t << (3 * TSH)) + ((c[:, 0] & (TS - 1)) << (2 * TSH)) + ((c[:, 1] & (TS - 1)) << TSH) + (c[:, 2] & (TS - 1))

    def flat_off(self, c, off):
        return self.flat(c + off)

    def pattern(self, c):
        """26-bit neighbour pattern of every voxel in c (N,3)."""
        code = np.zeros(len(c), np.int64)
        for k in range(26):
            code |= self.occ[self.flat(c + OFFS[k])].astype(np.int64) << k
        return code


# ------------------------------------------------------------------------------------------------
def gather_triangles(objects):
    """evaluated meshes of the objects -> world vertices (n,3) float64, triangles (m,3) int64."""
    dg = bpy.context.evaluated_depsgraph_get()
    Vs, Ts, off = [], [], 0
    for ob in objects:
        if ob.type != 'MESH':
            continue
        eo = ob.evaluated_get(dg)
        me = eo.to_mesh()
        me.calc_loop_triangles()
        nv, nt = len(me.vertices), len(me.loop_triangles)
        if nv == 0 or nt == 0:
            eo.to_mesh_clear()
            continue
        co = np.empty(nv * 3)
        me.vertices.foreach_get('co', co)
        tr = np.empty(nt * 3, np.int64)
        me.loop_triangles.foreach_get('vertices', tr)
        M = np.array(ob.matrix_world, dtype=np.float64)
        Vs.append(co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3])
        Ts.append(tr.reshape(-1, 3) + off)
        off += nv
        eo.to_mesh_clear()
    return np.vstack(Vs), np.vstack(Ts)


def shell_info(nv, T):
    """label per vertex (connected pieces) and per shell: is it closed (every edge has exactly two triangles)?"""
    a = np.concatenate([T[:, 0], T[:, 1], T[:, 2]])
    b = np.concatenate([T[:, 1], T[:, 2], T[:, 0]])
    lab = np.arange(nv)
    while True:
        m = np.minimum(lab[a], lab[b])
        new = lab.copy()
        np.minimum.at(new, a, m)
        np.minimum.at(new, b, m)
        new = new[new]
        if (new == lab).all():
            break
        lab = new
    ek = np.minimum(a, b) * nv + np.maximum(a, b)
    u, cnt = np.unique(ek, return_counts=True)
    bad = u[cnt != 2]
    open_labels = set(np.unique(lab[bad // nv]).tolist()) | set(np.unique(lab[bad % nv]).tolist())
    return lab, open_labels


def cap_holes(V, T):
    """close every boundary loop (edges used by one triangle only) with a fan to the loop centre, so that
    open shells (missing caps, holes) get a valid inside by ray parity. Used for the voxel fill only: the
    radius is measured against the ORIGINAL mesh, so the fake cap faces never shorten a radius."""
    nv = len(V)
    a = np.concatenate([T[:, 0], T[:, 1], T[:, 2]])
    b = np.concatenate([T[:, 1], T[:, 2], T[:, 0]])
    ek = np.minimum(a, b) * nv + np.maximum(a, b)
    u, inv, cnt = np.unique(ek, return_inverse=True, return_counts=True)
    bd = cnt[inv] == 1
    if not bd.any():
        return V, T, 0
    ba, bb = a[bd], b[bd]                          # directed boundary edges a->b as they appear in a triangle
    lab = np.arange(nv)
    while True:
        m = np.minimum(lab[ba], lab[bb])
        new = lab.copy()
        np.minimum.at(new, ba, m)
        np.minimum.at(new, bb, m)
        new = new[new]
        if (new == lab).all():
            break
        lab = new
    loops = np.unique(lab[ba])
    cen = np.zeros((len(loops), 3))
    for i, l in enumerate(loops):
        vs = np.unique(np.concatenate([ba[lab[ba] == l], bb[lab[bb] == l]]))
        cen[i] = V[vs].mean(0)
    cid = nv + np.searchsorted(loops, lab[ba])
    cap = np.stack([bb, ba, cid], 1)               # opposite direction of the existing face: consistent winding
    return np.vstack([V, cen]), np.vstack([T, cap]), len(loops)


def surface_samples(V, T, n, rng):
    A, B, C = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    cr = np.cross(B - A, C - A)
    area = np.linalg.norm(cr, axis=1) * 0.5
    ok = area > 1e-14
    p = area / area.sum()
    ti = rng.choice(len(T), size=n, p=p)
    r1, r2 = rng.random(n), rng.random(n)
    s = np.sqrt(r1)
    P = A[ti] * (1 - s)[:, None] + B[ti] * (s * (1 - r2))[:, None] + C[ti] * (s * r2)[:, None]
    N = cr[ti] / np.maximum(np.linalg.norm(cr[ti], axis=1), 1e-30)[:, None]
    return P, N, ok[ti]


def estimate_thin(bvh, V, T, diag, rng, nsamp=6000, pct=1.0):
    """thickness samples: from random surface points a ray goes inward; the hit distance is the local thickness.
    returns (1st percentile of the thickness, number of hits)."""
    P, N, ok = surface_samples(V, T, nsamp, rng)
    eps = 1e-5 * diag
    th = []
    for p, n, o in zip(P, N, ok):
        if not o:
            continue
        o3 = Vector(p - n * eps)
        d3 = Vector(-n)
        for _ in range(4):
            loc, nor, idx, dist = bvh.ray_cast(o3, d3)
            if loc is None:
                break
            # a hit on the far wall of the same solid has its outward normal along the ray;
            # a hit with the normal against the ray is another overlapping shell being entered: skip it
            if np.dot(np.array(nor), np.array(d3)) > 0.3:
                th.append(float(np.linalg.norm(np.array(loc) - p)))
                break
            o3 = Vector(np.array(loc) + np.array(d3) * eps)
    th = np.array(th) if th else np.array([diag / 50])
    return float(np.percentile(th, pct)), len(th)


# ------------------------------------------------------------------------------------------------
def _columns(Q, T, axis, dims):
    """ray parity along `axis` for the triangles T (voxel coordinates Q). Returns int64 keys of inside voxels.
    A voxel is inside if its centre lies between an odd and the next crossing of its column."""
    ua, va = [a for a in (0, 1, 2) if a != axis]
    ju, jv = 0.00123, 0.00079                    # jitter: a column never runs exactly along an edge
    A = Q[T]
    u, v, w = A[:, :, ua], A[:, :, va], A[:, :, axis]
    d = (u[:, 1] - u[:, 0]) * (v[:, 2] - v[:, 0]) - (u[:, 2] - u[:, 0]) * (v[:, 1] - v[:, 0])
    good = np.abs(d) > 1e-14
    iu0 = np.ceil(u.min(1) - 0.5 - ju).astype(np.int64)
    iu1 = np.floor(u.max(1) - 0.5 - ju).astype(np.int64)
    iv0 = np.ceil(v.min(1) - 0.5 - jv).astype(np.int64)
    iv1 = np.floor(v.max(1) - 0.5 - jv).astype(np.int64)
    nu = np.maximum(iu1 - iu0 + 1, 0)
    nv = np.maximum(iv1 - iv0 + 1, 0)
    cnt = np.where(good, nu * nv, 0)
    tri_ids = np.flatnonzero(cnt > 0)
    pix_l, w_l = [], []
    cs = np.cumsum(cnt[tri_ids])
    start = 0
    while start < len(tri_ids):
        base = cs[start - 1] if start else 0
        end = int(np.searchsorted(cs, base + 4_000_000, side='right'))
        end = max(end, start + 1)
        ids = tri_ids[start:end]
        start = end
        rep = cnt[ids]
        tot = int(rep.sum())
        tid = np.repeat(ids, rep)
        loc = np.arange(tot) - np.repeat(np.cumsum(rep) - rep, rep)
        nvv = nv[tid]
        pu = iu0[tid] + loc // nvv
        pv = iv0[tid] + loc % nvv
        x = pu + 0.5 + ju
        y = pv + 0.5 + jv
        u0, u1, u2 = u[tid, 0], u[tid, 1], u[tid, 2]
        v0, v1, v2 = v[tid, 0], v[tid, 1], v[tid, 2]
        dd = d[tid]
        l1 = ((x - u0) * (v2 - v0) - (u2 - u0) * (y - v0)) / dd
        l2 = ((u1 - u0) * (y - v0) - (x - u0) * (v1 - v0)) / dd
        l0 = 1 - l1 - l2
        ins = (l0 >= 0) & (l1 >= 0) & (l2 >= 0)
        tid, pu, pv, l0, l1, l2 = tid[ins], pu[ins], pv[ins], l0[ins], l1[ins], l2[ins]
        wv = l0 * w[tid, 0] + l1 * w[tid, 1] + l2 * w[tid, 2]
        pix_l.append(pu * 65536 + pv)
        w_l.append(wv)
    if not pix_l:
        return np.zeros(0, np.int64)
    pix = np.concatenate(pix_l)
    wv = np.concatenate(w_l)
    o = np.lexsort((wv, pix))
    pix, wv = pix[o], wv[o]
    first = np.r_[True, pix[1:] != pix[:-1]]
    gid = np.cumsum(first) - 1
    st = np.flatnonzero(first)
    c = np.diff(np.r_[st, len(pix)])
    rank = np.arange(len(pix)) - st[gid]
    valid = rank < (c - c % 2)[gid]               # an odd last crossing (open mesh) is dropped
    pix, wv, rank = pix[valid], wv[valid], rank[valid]
    ev = (rank % 2) == 0
    a, b, pp = wv[ev], wv[~ev], pix[ev]
    k0 = np.ceil(a - 0.5).astype(np.int64)
    k1 = np.ceil(b - 0.5).astype(np.int64)
    n = np.maximum(k1 - k0, 0)
    tot = int(n.sum())
    if tot == 0:
        return np.zeros(0, np.int64)
    idx = np.repeat(np.arange(len(n)), n)
    kk = k0[idx] + (np.arange(tot) - np.repeat(np.cumsum(n) - n, n))
    iu = pp[idx] >> 16
    iv = pp[idx] & 65535
    cc = [None, None, None]
    cc[ua], cc[va], cc[axis] = iu, iv, kk
    return (cc[0] * dims[1] + cc[1]) * dims[2] + cc[2]


def fill_inside(V, T, lab, open_labels, origin, h, dims):
    """inside voxel keys (sorted, unique) of the union of all shells."""
    Q = (V - origin) / h
    tl = lab[T[:, 0]]
    keys = []
    for s in np.unique(tl):
        Ts = T[tl == s]
        if int(s) in open_labels:
            ks = [_columns(Q, Ts, ax, dims) for ax in (0, 1, 2)]
            allk = np.concatenate(ks)
            u, c = np.unique(allk, return_counts=True)
            keys.append(u[c >= 2])
        else:
            keys.append(_columns(Q, Ts, 2, dims))
    return np.unique(np.concatenate(keys))


# ------------------------------------------------------------------------------------------------
def distance_layers(tl):
    """layer index (6-neighbour distance to the outside, 1 = surface layer) for every voxel; stored in tl.dt."""
    c = tl.c
    border = np.zeros(len(c), bool)
    for k in np.flatnonzero(IS6):
        border |= tl.occ[tl.flat(c + OFFS[k])] == 0
    fc = c[border]
    tl.dt[tl.flat(fc)] = 1
    layer = 1
    sixes = OFFS[IS6]
    while len(fc):
        nc_l, nf_l = [], []
        for off in sixes:
            nc = fc + off
            f = tl.flat(nc)
            m = (tl.occ[f] == 1) & (tl.dt[f] == 0)
            nc_l.append(nc[m])
            nf_l.append(f[m])
        nc = np.concatenate(nc_l)
        nf = np.concatenate(nf_l)
        if len(nf) == 0:
            break
        uf, ui = np.unique(nf, return_index=True)
        layer += 1
        tl.dt[uf] = layer
        fc = nc[ui]
    return layer


def thin(tl, cache, stats):
    """distance-ordered, parity-class parallel thinning. Returns shifted coordinates of the remaining voxels."""
    c = tl.c
    f_all = tl.flat(c)
    d_all = tl.dt[f_all]
    o = np.argsort(d_all, kind='stable')
    c, f_all, d_all = c[o], f_all[o], d_all[o]
    maxd = int(d_all[-1])
    bounds = np.searchsorted(d_all, np.arange(1, maxd + 2))
    pc = np.zeros((0, 3), np.int32)
    pf = np.zeros(0, np.int64)
    rounds = 0
    for lvl in range(1, maxd + 1):
        s, e = bounds[lvl - 1], bounds[lvl]
        pc = np.concatenate([pc, c[s:e]])
        pf = np.concatenate([pf, f_all[s:e]])
        while True:
            rounds += 1
            pcls = (pc[:, 0] & 1) | ((pc[:, 1] & 1) << 1) | ((pc[:, 2] & 1) << 2)
            removed = 0
            for cls in range(8):
                sel = np.flatnonzero(pcls == cls)
                if len(sel) == 0:
                    continue
                code = tl.pattern(pc[sel])
                dele = cache.lookup(code)
                if dele.any():
                    tl.occ[pf[sel[dele]]] = 0
                    removed += int(dele.sum())
            alive = tl.occ[pf] == 1
            pc, pf = pc[alive], pf[alive]
            if removed == 0:
                break
    stats['thin_rounds'] = rounds
    stats['thin_levels'] = maxd
    return pc


# ------------------------------------------------------------------------------------------------
def build_graph(sc):
    """skeleton voxel coordinates (K,3) -> adjacency (list of sets) on 26 neighbours, triangles removed."""
    K = len(sc)
    key = (sc[:, 0].astype(np.int64) << 42) | (sc[:, 1].astype(np.int64) << 21) | sc[:, 2].astype(np.int64)
    o = np.argsort(key)
    ks = key[o]
    ea, eb = [], []
    for off in OFFS:
        if tuple(off) <= (0, 0, 0):
            continue
        nk = ((sc[:, 0] + off[0]).astype(np.int64) << 42) | ((sc[:, 1] + off[1]).astype(np.int64) << 21) | (sc[:, 2] + off[2]).astype(np.int64)
        p = np.searchsorted(ks, nk)
        p = np.minimum(p, K - 1)
        hit = ks[p] == nk
        ea.append(np.flatnonzero(hit))
        eb.append(o[p[hit]])
    ea = np.concatenate(ea) if ea else np.zeros(0, int)
    eb = np.concatenate(eb) if eb else np.zeros(0, int)
    adj = [set() for _ in range(K)]
    for a, b in zip(ea.tolist(), eb.tolist()):
        adj[a].add(b)
        adj[b].add(a)
    # remove the longest edge of every triangle (keeps connectivity: the other two edges remain)
    d2 = lambda a, b: int(((sc[a] - sc[b]) ** 2).sum())
    order = sorted(zip(ea.tolist(), eb.tolist()), key=lambda e: -d2(*e))
    for a, b in order:
        if b not in adj[a]:
            continue
        l = d2(a, b)
        for cn in adj[a] & adj[b]:
            if d2(a, cn) <= l and d2(b, cn) <= l:
                adj[a].discard(b)
                adj[b].discard(a)
                break
    return adj


def components_of(adj, alive=None):
    n = len(adj)
    seen = np.zeros(n, bool)
    comps = []
    for s in range(n):
        if seen[s] or (alive is not None and not alive[s]):
            continue
        st = [s]
        seen[s] = True
        comp = []
        while st:
            x = st.pop()
            comp.append(x)
            for y in adj[x]:
                if not seen[y]:
                    seen[y] = True
                    st.append(y)
        comps.append(comp)
    return comps


def extract_chains(adj, alive):
    """chains between key nodes (degree != 2). Each chain = list of nodes from key node to key node.
    Also returns closed loops without key node as chains with first == last."""
    chains = []
    visited = set()          # directed first edges used
    key_nodes = [i for i in range(len(adj)) if alive[i] and len(adj[i]) != 2]
    seen_edge = set()
    for k in key_nodes:
        for nb in adj[k]:
            if (k, nb) in seen_edge:
                continue
            path = [k, nb]
            prev, cur = k, nb
            while len(adj[cur]) == 2:
                nxt = [x for x in adj[cur] if x != prev][0]
                prev, cur = cur, nxt
                path.append(cur)
                if cur == k:
                    break
            seen_edge.add((path[0], path[1]))
            seen_edge.add((path[-1], path[-2]))
            chains.append(path)
    # pure cycles
    used = np.zeros(len(adj), bool)
    for ch in chains:
        for x in ch:
            used[x] = True
    for s in range(len(adj)):
        if alive[s] and not used[s] and len(adj[s]) == 2:
            path = [s]
            prev, cur = s, next(iter(adj[s]))
            while cur != s:
                path.append(cur)
                used[cur] = True
                nxt = [x for x in adj[cur] if x != prev][0]
                prev, cur = cur, nxt
            used[s] = True
            path.append(s)
            chains.append(path)
    return chains


def prune_spurs(adj, pos, rad, tau, noise, stats, alive=None):
    """remove terminal branches with protrusion < tau * radius at the junction + noise (metres). Edits adj in place."""
    n = len(adj)
    if alive is None:
        alive = np.ones(n, bool)
    rounds = 0
    removed_total = 0
    while True:
        rounds += 1
        chains = extract_chains(adj, alive)
        term = []
        inc = {}
        for ci, ch in enumerate(chains):
            for e in (ch[0], ch[-1]):
                inc.setdefault(e, []).append(ci)
        cand = {}
        length = {}
        for ci, ch in enumerate(chains):
            if len(adj[ch[0]]) == 1 and len(adj[ch[-1]]) >= 3:
                path = ch
            elif len(adj[ch[-1]]) == 1 and len(adj[ch[0]]) >= 3:
                path = ch[::-1]
            else:
                continue
            pts = pos[path]
            L = float(np.linalg.norm(pts[1:] - pts[:-1], axis=1).sum())
            length[ci] = L
            p = L + rad[path[0]] - rad[path[-1]]
            if p < tau * rad[path[-1]] + noise:
                cand[ci] = path
        if not cand:
            break
        # at a junction where every incident chain is a candidate, the longest one stays
        junc = {}
        for ci, path in cand.items():
            junc.setdefault(path[-1], []).append(ci)
        for j, cl in junc.items():
            if len(cl) == len(inc.get(j, [])) and len(cl) >= 1:
                keep = max(cl, key=lambda x: length[x])
                cand.pop(keep)
        if not cand:
            break
        for ci, path in cand.items():
            for x in path[:-1]:
                for y in list(adj[x]):
                    adj[y].discard(x)
                adj[x].clear()
                alive[x] = False
            removed_total += len(path) - 1
    stats['prune_rounds'] = rounds
    stats['pruned_voxels'] = removed_total
    return alive


def contract_junctions(adj, alive, pos, thr, stats):
    """a 26-neighbour skeleton makes a junction out of several touching degree-3 voxels. Chains that join two
    junction nodes and are shorter than thr (metres) are collapsed into one node at the mean position."""
    merged = 0
    for _ in range(50):
        chains = extract_chains(adj, alive)
        did = False
        for ch in chains:
            a, b = ch[0], ch[-1]
            if a == b or len(adj[a]) < 3 or len(adj[b]) < 3 or not alive[a] or not alive[b]:
                continue
            if b not in adj[a] and len(ch) == 2:
                continue
            pts = pos[ch]
            if float(np.linalg.norm(pts[1:] - pts[:-1], axis=1).sum()) >= thr:
                continue
            if any(not alive[x] for x in ch):
                continue
            pos[a] = pts.mean(0)
            for x in ch[1:]:
                for y in list(adj[x]):
                    adj[y].discard(x)
                    if y != a and y not in ch:
                        adj[a].add(y)
                        adj[y].add(a)
                adj[x].clear()
                alive[x] = False
                merged += 1
            adj[a].discard(a)
            did = True
        if not did:
            break
    stats['junction_nodes_merged'] = merged


# ------------------------------------------------------------------------------------------------
def skeletonize(objects, detail=0.75, thin_div=2.5, budget=6_000_000, bridge=4.0, keep_every=2,
                smooth=2, seed=1, noise_voxels=None, junction_voxels=4.0, return_debug=False):
    """centre-line graph of the shape formed by `objects` (list of mesh objects). See the file header.
    detail   0..1: 0 = few branches (big spurs removed), 1 = keep nearly everything (default 0.75)
    thin_div voxel size = thin thickness / thin_div (2.5: thinnest tube is about 2.5 voxels across)
    budget   most inside voxels allowed; the voxel size grows until the mesh volume fits
    noise_voxels  default 12*(1-detail). A spur shorter than this many voxels (beyond the tau rule) is voxel noise and is removed
    bridge   components are joined if the gap is below bridge * (sum of the two end radii); 0 = never
    """
    tm = {}
    t0 = time.perf_counter()
    stats = {}
    V, T = gather_triangles(objects)
    nv = len(V)
    Vc, Tc, ncap = cap_holes(V, T)
    lab, open_labels = shell_info(len(Vc), Tc)
    lo, hi = V.min(0), V.max(0)
    diag = float(np.linalg.norm(hi - lo))
    bvh = BVHTree.FromPolygons([tuple(v) for v in V.tolist()], [tuple(t) for t in T.tolist()])
    tm['gather'] = time.perf_counter() - t0
    t1 = time.perf_counter()
    rng = np.random.default_rng(seed)
    thin_t, nhits = estimate_thin(bvh, V, T, diag, rng)
    vol = abs(float(np.einsum('ij,ij->i', V[T[:, 0]], np.cross(V[T[:, 1]], V[T[:, 2]])).sum()) / 6.0)
    h = max(thin_t / thin_div, (max(vol, 1e-12) / budget) ** (1.0 / 3.0), diag / 3000.0)
    stats.update(thin_thickness=thin_t, volume=vol, h=h, diag=diag, open_shells=len(open_labels), capped_loops=ncap,
                 shells=int(len(np.unique(lab))))
    tm['size'] = time.perf_counter() - t1
    t1 = time.perf_counter()
    origin = lo - 3.0 * h
    dims = np.ceil((hi - lo) / h).astype(np.int64) + 8
    keys = fill_inside(Vc, Tc, lab, open_labels, origin, h, dims)
    if len(keys) == 0:
        return {'nodes': [], 'edges': [], 'meta': {'stats': stats, 'timing': tm}}
    x = keys // (dims[1] * dims[2])
    y = (keys // dims[2]) % dims[1]
    z = keys % dims[2]
    coords = np.stack([x, y, z], 1)
    stats['voxels'] = int(len(keys))
    tm['fill'] = time.perf_counter() - t1
    t1 = time.perf_counter()
    tl = Tiles(coords)
    del keys, x, y, z
    layers = distance_layers(tl)
    stats['tiles'] = int(tl.ntiles)
    stats['layers'] = int(layers)
    stats['mem_mb'] = float((tl.occ.nbytes + tl.dt.nbytes + tl.c.nbytes) / 1e6)
    tm['tiles_distance'] = time.perf_counter() - t1
    tm['build_structure'] = tm['gather'] + tm['size'] + tm['fill'] + tm['tiles_distance']
    # ---- extract
    t1 = time.perf_counter()
    cache = PatternCache()
    sc = thin(tl, cache, stats)
    stats['skeleton_voxels'] = int(len(sc))
    stats['patterns'] = int(len(cache.codes))
    tm['thin'] = time.perf_counter() - t1
    t1 = time.perf_counter()
    adj = build_graph(sc)
    pos = (sc.astype(np.float64) - tl.shift + 0.5) * h + origin
    tm['graph'] = time.perf_counter() - t1
    tm['extract'] = tm['thin'] + tm['graph']
    # ---- prune
    t1 = time.perf_counter()
    rad = np.empty(len(pos))
    for i, p in enumerate(pos):
        rad[i] = bvh.find_nearest(Vector(p))[3]
    tm['radius'] = time.perf_counter() - t1
    t1 = time.perf_counter()
    tau = 2.0 * (0.05 / 2.0) ** float(detail)
    if noise_voxels is None:
        noise_voxels = 12.0 * (1.0 - float(detail))
    stats['tau'] = tau
    stats['noise_voxels'] = noise_voxels
    alive = prune_spurs(adj, pos, rad, tau, noise_voxels * h, stats)
    contract_junctions(adj, alive, pos, junction_voxels * h, stats)
    alive = prune_spurs(adj, pos, rad, tau, noise_voxels * h, stats, alive)
    contract_junctions(adj, alive, pos, junction_voxels * h, stats)
    comps = components_of(adj, alive)
    stats['components_before_filter'] = len(comps)
    # drop specks: a component shorter than its own radius plus 4 voxels and not near anything big
    keepc = []
    for comp in comps:
        pts = pos[comp]
        ext = float(np.linalg.norm(pts.max(0) - pts.min(0)))
        if ext + 2 * rad[comp].max() >= 4 * h or len(comps) == 1:
            keepc.append(comp)
    for comp in comps:
        if comp not in keepc:
            for x in comp:
                alive[x] = False
                adj[x].clear()
    comps = keepc
    # bridge components (separate rigid pieces are one shape): minimum spanning tree over component distances
    if bridge > 0 and len(comps) > 1:
        comps = _bridge(comps, adj, pos, rad, bridge, stats)
    # final polylines: smoothing, thinning of nodes
    nodes, edges = _finish(adj, alive, pos, rad, bvh, smooth, keep_every, h)
    tm['prune_finish'] = time.perf_counter() - t1
    tm['total'] = time.perf_counter() - t0
    stats['nodes'] = len(nodes)
    out = {'name': 'm1_voxel', 'nodes': nodes, 'edges': edges, 'meta': {'stats': stats, 'timing': tm}}
    return out


def _bridge(comps, adj, pos, rad, bridge, stats):
    """join components by their closest node pair when gap <= bridge * (r_a + r_b)."""
    nc = len(comps)
    pts = [pos[c] for c in comps]
    link = []
    for i in range(nc):
        for j in range(i + 1, nc):
            P, Q = pts[i], pts[j]
            # limit work: subsample large components
            Pi = np.arange(len(P)) if len(P) <= 400 else np.linspace(0, len(P) - 1, 400).astype(int)
            Qi = np.arange(len(Q)) if len(Q) <= 400 else np.linspace(0, len(Q) - 1, 400).astype(int)
            D = np.linalg.norm(P[Pi][:, None, :] - Q[Qi][None, :, :], axis=2)
            k = np.unravel_index(D.argmin(), D.shape)
            a, b = comps[i][Pi[k[0]]], comps[j][Qi[k[1]]]
            link.append((float(D[k]), i, j, a, b))
    link.sort()
    par = list(range(nc))

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    nb = 0
    for d, i, j, a, b in link:
        if find(i) == find(j):
            continue
        if d <= bridge * (rad[a] + rad[b]):
            par[find(i)] = find(j)
            adj[a].add(b)
            adj[b].add(a)
            nb += 1
    stats['bridges'] = nb
    return comps


def _finish(adj, alive, pos, rad, bvh, smooth, keep_every, h):
    """smooth interior nodes of chains, keep key nodes and every keep_every-th chain node, recompute radius."""
    n = len(adj)
    chains = extract_chains(adj, alive)
    p = pos.copy()
    # Laplacian smoothing along chains (end/key nodes fixed)
    for _ in range(smooth):
        q = p.copy()
        for ch in chains:
            if len(ch) < 3:
                continue
            idx = np.array(ch[1:-1])
            a = np.array(ch[:-2])
            b = np.array(ch[2:])
            q[idx] = 0.25 * p[a] + 0.5 * p[idx] + 0.25 * p[b]
        p = q
    keep = set()
    for ch in chains:
        keep.add(ch[0])
        keep.add(ch[-1])
        for i in range(0, len(ch), max(keep_every, 1)):
            keep.add(ch[i])
    newid = {}
    nodes = []
    for i in sorted(keep):
        newid[i] = len(nodes)
        r = bvh.find_nearest(Vector(p[i]))[3]
        nodes.append([float(p[i][0]), float(p[i][1]), float(p[i][2]), float(r)])
    edges = set()
    for ch in chains:
        kept = [x for i, x in enumerate(ch) if x in keep and (i % max(keep_every, 1) == 0 or i == len(ch) - 1 or i == 0)]
        for a, b in zip(kept[:-1], kept[1:]):
            if a != b:
                edges.add((min(newid[a], newid[b]), max(newid[a], newid[b])))
    # isolated alive nodes without edges are dropped
    return nodes, sorted(edges)
