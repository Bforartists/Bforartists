# SPDX-License-Identifier: GPL-2.0-or-later
"""graph.py - from a raw centre-line graph to a rooted tree with good joints (steps 2 to 4 of Quick Rig from Mesh).

Purpose
    Takes the centre-line graph of skeleton_contract.py or skeleton_voxel.py (nodes with a radius, edges, several
    pieces possible) and turns it into what chains.py needs: ONE ROOTED TREE PER PIECE with true inside radii and
    junctions placed where the child limb leaves the thickness of its parent.
    Steps, in the order the tool runs them (each one is a function, so the C++ port can follow them):
      load_graph      list of nodes/edges -> Graph (python lists, mutable; nodes can be inserted)
      inside_radii    true inside radius of every node: distance to the nearest surface point (BVH). The radius the
                      two centre-line methods return is a mean distance of mapped vertices and is 10 to 20 % too large.
      join_pieces     pieces are joined ONLY when they touch or overlap or are closer than a small limit relative to
                      their thickness. Unrelated objects stay separate pieces (weak point 2 of the brief).
      choose_root     the root node of a piece: lowest point, thickest point or the node nearest the 3D cursor.
      make_tree       shortest-path tree from the root (a cycle is cut at its far end), children lists.
      place_junctions (weak point 1) every child that is not the continuation of its parent is re-attached where
                      it LEAVES the volume of the parent (contraction puts hubs inside thick parts).
      through_child   which child continues the chain at a junction: thickest and straightest (weak point 3).
    Connection: ops.py calls centre_line() then, per piece, choose_root/make_tree/place_junctions; chains.py reads
    the Tree (children, through) and the Graph (P, Rin).

Invariants / limits
    * Everything is in world space, metres. Node radii: Graph.R = radius of the centre-line method (used only for
      the join test of loose pieces and the Auto cross-check), Graph.Rin = true inside radius (used everywhere else).
    * join_pieces uses the nearest sample points of two pieces, so it joins at touching places, not at mesh contact
      points; an object that only touches another one with a flat face is joined at the nearest centre-line points.
    * place_junctions needs the parent line to be a chain (through links); it never moves a node that is not a
      junction, and it leaves a child alone when the child never leaves the parent's volume (a stub).
    * Cycles: make_tree cuts every cycle once (the edge farthest from the root), so a ring (hose, wheel) becomes
      a chain that stops one bone short of closing; the bone count of a ring is therefore one less than a ring has.
"""
import heapq
import math
import time
import numpy as np

# ------------------------------------------------------------------------------------------------
# data
# ------------------------------------------------------------------------------------------------


class Graph:
    """centre-line graph in python lists: P positions (numpy 3-vectors), R centre-line radius, Rin true inside
    radius, adj neighbour sets. Nodes may be added (split edges) but are never deleted; a node without edges is dead."""

    def __init__(self, nodes, edges):
        self.P = [np.array(n[:3], float) for n in nodes]
        self.R = [float(n[3]) if len(n) > 3 else 0.0 for n in nodes]
        self.Rin = list(self.R)
        self.face = [-1] * len(nodes)      # nearest mesh triangle per node (set by inside_radii), -1 = unknown
        self.adj = [set() for _ in nodes]
        for a, b in edges:
            if a != b:
                self.adj[a].add(b)
                self.adj[b].add(a)

    def __len__(self):
        return len(self.P)

    def add_node(self, p, r, rin):
        self.P.append(np.array(p, float))
        self.R.append(float(r))
        self.Rin.append(float(rin))
        self.face.append(-1)
        self.adj.append(set())
        return len(self.P) - 1

    def link(self, a, b):
        self.adj[a].add(b)
        self.adj[b].add(a)

    def unlink(self, a, b):
        self.adj[a].discard(b)
        self.adj[b].discard(a)

    def split_edge(self, a, b, t):
        """insert a node on edge (a,b) at fraction t from a; returns its id."""
        p = self.P[a] + (self.P[b] - self.P[a]) * t
        w = self.add_node(p, self.R[a] + (self.R[b] - self.R[a]) * t, self.Rin[a] + (self.Rin[b] - self.Rin[a]) * t)
        self.face[w] = self.face[a] if t < 0.5 else self.face[b]
        self.unlink(a, b)
        self.link(a, w)
        self.link(w, b)
        return w

    def pieces(self):
        """connected pieces as lists of node ids (nodes without edges are dead and not listed)."""
        seen = [False] * len(self.P)
        out = []
        for s in range(len(self.P)):
            if seen[s] or not self.adj[s]:
                continue
            stack, comp = [s], []
            seen[s] = True
            while stack:
                u = stack.pop()
                comp.append(u)
                for v in self.adj[u]:
                    if not seen[v]:
                        seen[v] = True
                        stack.append(v)
            out.append(comp)
        return out

    def ends(self):
        return sum(1 for a in self.adj if len(a) == 1)


def load_graph(nodes, edges):
    return Graph(nodes, edges)


def inside_radii(g, bvh):
    """true inside radius of every node = distance to the nearest surface point (BVH find_nearest). Lower bound
    1e-6 of nothing: nodes outside the mesh (open meshes) simply get their distance to the surface."""
    from mathutils import Vector
    for i, p in enumerate(g.P):
        if not g.adj[i]:
            continue
        hit = bvh.find_nearest(Vector(p.tolist()))
        g.Rin[i] = float(hit[3]) if hit[3] is not None else g.R[i]
        g.face[i] = int(hit[2]) if hit[2] is not None else -1


def finish_radii(g, floor=0.6):
    """after joining: Rin = max(inside radius, floor * radius of the centre-line method). The end nodes of a short rod lie on its cap,
    where the inside radius is 0; the method's radius still says how thick the rod is, so bones and tolerances stay sensible."""
    for i in range(len(g)):
        if g.adj[i]:
            g.Rin[i] = max(g.Rin[i], floor * g.R[i])


def refine_centre(g, bvh, spacing=1.0, rounds=3, rays=12, max_nodes=6000):
    """Put the nodes of a contraction graph into the middle of the tube (weak point 1, thick parts).
    The contraction graph has a node every 1 to 2 radii and the straight line between two nodes cuts across a bent limb. Here
      1. every edge longer than `spacing` x its local radius is cut into pieces of about that length;
      2. every node with two neighbours is moved to the centre of its cross-section: `rays` rays are cast from the node in the
         plane perpendicular to the line, hits farther than 3 inside radii are ignored (another part of the shape), the node
         moves to the mean of the hit points, by at most 0.6 inside radius per round, along the plane only;
      3. the inside radius of all nodes is measured again.
    Junction nodes, end nodes and nodes whose rays mostly miss (open meshes) stay where they are. Voxel graphs are centred
    already and are not refined."""
    from mathutils import Vector
    import math as _m
    # 1. subdivide
    for a in range(len(g)):
        if len(g) > max_nodes:
            break
        for b in list(g.adj[a]):
            if a < b:
                L = float(np.linalg.norm(g.P[a] - g.P[b]))
                r = max(0.5 * (g.Rin[a] + g.Rin[b]), 1e-9)
                n = int(L / (spacing * r))
                if n >= 2:
                    cur = a
                    for k in range(1, n):
                        w = g.split_edge(cur, b, 1.0 / (n - k + 1))
                        cur = w
    # 2. centre
    ang = [2 * _m.pi * k / rays for k in range(rays)]
    for _ in range(rounds):
        newP = {}
        for i in range(len(g)):
            nb = list(g.adj[i])
            if len(nb) != 2:
                continue
            t = _unit(g.P[nb[0]] - g.P[nb[1]])
            if float(np.linalg.norm(t)) < 0.5:
                continue
            h = np.array([1.0, 0, 0]) if abs(t[0]) < 0.9 else np.array([0, 1.0, 0])
            u = _unit(np.cross(t, h))
            v = np.cross(t, u)
            r = max(g.Rin[i], 1e-9)
            pts = []
            o = Vector(g.P[i].tolist())
            for a_ in ang:
                d = u * _m.cos(a_) + v * _m.sin(a_)
                hit = bvh.ray_cast(o, Vector(d.tolist()), 3.0 * r)
                if hit[0] is not None:
                    pts.append(np.array(hit[0]))
            if len(pts) < 0.7 * rays:
                continue
            m = np.mean(pts, axis=0)
            dlt = m - g.P[i]
            dlt -= t * float(dlt @ t)
            ln = float(np.linalg.norm(dlt))
            if ln > 0.6 * r:
                dlt *= 0.6 * r / ln
            newP[i] = g.P[i] + dlt
        for i, p in newP.items():
            g.P[i] = p
    # 3. radii
    inside_radii(g, bvh)


# ------------------------------------------------------------------------------------------------
# joining pieces (weak point 2)
# ------------------------------------------------------------------------------------------------
def _samples(g, comp, step_scale=0.5, cap=24):
    """sample points along the edges of a piece: (position, edge a, edge b, t, Rin). Dense enough that the closest
    pair of two pieces is found to about half a radius."""
    pts, meta = [], []
    for a in comp:
        for b in g.adj[a]:
            if a < b:
                L = float(np.linalg.norm(g.P[b] - g.P[a]))
                r = max(min(g.Rin[a], g.Rin[b]), 1e-9)
                n = int(min(cap, max(1, math.ceil(L / (step_scale * r)))))
                for k in range(n + 1):
                    t = k / n
                    pts.append(g.P[a] + (g.P[b] - g.P[a]) * t)
                    meta.append((a, b, t, g.Rin[a] + (g.Rin[b] - g.Rin[a]) * t))
    if not pts:      # a piece of one lone node (cannot happen after load: such nodes have no edge); kept for safety
        pts = [g.P[c] for c in comp]
        meta = [(c, c, 0.0, g.Rin[c]) for c in comp]
    return np.array(pts), meta


def face_shells(F, nverts):
    """shell (connected mesh piece) label per triangle, by label propagation over the triangle edges."""
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    lab = np.arange(nverts)
    a, b = e[:, 0], e[:, 1]
    while True:
        m = np.minimum(lab[a], lab[b])
        new = lab.copy()
        np.minimum.at(new, a, m)
        np.minimum.at(new, b, m)
        new = new[new]
        if np.array_equal(new, lab):
            break
        lab = new
    return lab[F[:, 0]]


def touching_shells(V, F, face_label, eps, max_shells=80):
    """pairs of shells whose surfaces touch or overlap: BVH trees of the shells, each grown by eps[label] (metres), and the
    pairs of triangles whose boxes overlap (BVHTree.overlap). Returns a set of (a, b) with a < b, or None when there are too many
    shells to test (the skeleton gap rule alone is used then)."""
    from mathutils.bvhtree import BVHTree
    labels = [l for l in np.unique(face_label) if l in eps]
    if len(labels) > max_shells:
        return None
    vl = [tuple(v) for v in V.tolist()]
    trees = {}
    for l in labels:
        tris = [tuple(t) for t in F[face_label == l].tolist()]
        trees[l] = BVHTree.FromPolygons(vl, tris, epsilon=float(eps[l]))
    out = set()
    for ia, la in enumerate(labels):
        for lb in labels[ia + 1:]:
            if trees[la].overlap(trees[lb]):
                out.add((int(la), int(lb)))
    return out


def join_pieces(g, gap_factor=1.0, touch=None, face_label=None):
    """Join pieces that touch, overlap or are close, so unrelated objects stay apart (weak point 2).
    Two pieces are joined when EITHER
      * their meshes touch: some shell of one piece and some shell of the other are in `touch` (touching_shells), OR
      * the gap is small: gap = distance between two sample points of the two centre lines - (inside radius of one + inside
        radius of the other) = the distance between the two surfaces seen from the centre lines (negative = overlap), and
        gap <= gap_factor * (the smaller of the two pieces' largest inside radius, their thickness). The factor 1.0 joins the
        blocks of a robot arm that have a gap of 0.86 of their thickness; a duck and a tentacle 0.3 m apart stay apart.
    The shells of a piece are the shells of the mesh triangles nearest to its nodes (g.face, face_label).
    All pairs are measured once, then joined smallest gap first (Kruskal on the pieces); the join point is inserted
    into the edges and an edge connects the two points. Returns the number of joins."""
    comps = g.pieces()
    nc = len(comps)
    if nc <= 1:
        return 0
    shells = []
    for c in comps:
        shells.append({int(face_label[g.face[n]]) for n in c if g.face[n] >= 0} if face_label is not None else set())
    thick = [max(max(g.Rin[n], g.R[n]) for n in c) for c in comps]   # R (centre-line method) too: the end nodes of a short rod lie on its cap, where the inside radius is 0
    S = [_samples(g, c) for c in comps]
    best = {}        # (i,j) -> (gap, dist, ia, ib)
    for i in range(nc):
        A = S[i][0]
        ra = np.array([m[3] for m in S[i][1]])
        for j in range(i + 1, nc):
            B = S[j][0]
            rb = np.array([m[3] for m in S[j][1]])
            bi, bj, bgap, bd = 0, 0, 1e30, 0.0
            for s0 in range(0, len(A), 512):
                D = np.linalg.norm(A[s0:s0 + 512, None, :] - B[None, :, :], axis=2)
                G = D - (ra[s0:s0 + 512, None] + rb[None, :])
                k = np.unravel_index(np.argmin(G), G.shape)
                if G[k] < bgap:
                    bgap, bi, bj, bd = float(G[k]), s0 + int(k[0]), int(k[1]), float(D[k])
            best[(i, j)] = (bgap, bd, bi, bj)
    parent = list(range(nc))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    joins = 0
    for (i, j), (gap, d, ia, ib) in sorted(best.items(), key=lambda kv: kv[1][0]):
        near = gap <= gap_factor * max(min(thick[i], thick[j]), 1e-9)
        meshes_touch = touch is not None and any((min(a, b), max(a, b)) in touch for a in shells[i] for b in shells[j])
        if not (near or meshes_touch):
            continue          # the limit depends on the pair, so a later pair may still qualify
        if find(i) == find(j):
            continue
        parent[find(i)] = find(j)
        na = _attach(g, S[i][1][ia])
        nb = _attach(g, S[j][1][ib])
        g.link(na, nb)
        joins += 1
    return joins


def _attach(g, m):
    """node at a sample (a,b,t): the end node when t is near an end, else a node inserted into the edge."""
    a, b, t, _r = m
    if t <= 0.08 or a == b:
        return a
    if t >= 0.92:
        return b
    if b not in g.adj[a]:        # edge was split by an earlier join; find the piece of it that holds t (rare)
        return a if t < 0.5 else b
    return g.split_edge(a, b, t)


# ------------------------------------------------------------------------------------------------
# roots and trees
# ------------------------------------------------------------------------------------------------
def _dist_from(g, src, nodes):
    """Dijkstra distances (edge lengths) from src inside one piece."""
    dist = {src: 0.0}
    h = [(0.0, src)]
    while h:
        d, u = heapq.heappop(h)
        if d > dist.get(u, 1e30):
            continue
        for v in g.adj[u]:
            nd = d + float(np.linalg.norm(g.P[u] - g.P[v]))
            if nd < dist.get(v, 1e30):
                dist[v] = nd
                heapq.heappush(h, (nd, v))
    return dist


def merge_hubs(g, bvh=None, factor=1.0, max_rounds=60, x0=None):
    """Round 2, point 2: junctions closer than one local radius are ONE hub.
    A junction is a node with three or more neighbours. Two junctions are joined by a path of nodes with two neighbours (or directly by an edge);
    when the length of that path is below `factor` x the larger inside radius of the two ends, both become one node (at the middle, the path
    nodes are dropped, the neighbours of the second junction move to the first). Repeated until nothing changes (a ladder of short links in a
    flat palm collapses to one hub). The hub's radius is the larger of the two, or measured again with the BVH when one is given.
    Why: the centre-line methods put several junctions into a thick part (glove palm, octopus body, a crown of banana stems); the tree then
    has a ladder of tiny chains there and the limbs hang on different rungs. With one hub the limbs leave one place and place_junctions
    puts every limb's first joint at the rim of the hub like for any other body. x0: x of the mirror plane of a symmetric shape: a hub within 0.6 radii
    of the plane is put ON it (the midpoint of two asymmetric junctions made the balloon dog's front legs lose their mirror partner at factor 2). Returns the number of merges."""
    from mathutils import Vector
    merged = 0
    for _ in range(max_rounds):
        cands = []
        for u in range(len(g)):
            if len(g.adj[u]) < 3:
                continue
            for v0 in g.adj[u]:
                path, length, prev, cur = [], 0.0, u, v0
                while True:
                    length += float(np.linalg.norm(g.P[cur] - g.P[prev]))
                    if len(g.adj[cur]) != 2 or cur == u:
                        break
                    path.append(cur)
                    nxt = [x for x in g.adj[cur] if x != prev]
                    if not nxt:
                        break
                    prev, cur = cur, nxt[0]
                    if length > 4.0 * max(g.Rin[u], 1e-9):
                        break
                if cur != u and len(g.adj[cur]) >= 3 and length < factor * max(g.Rin[u], g.Rin[cur], 1e-9):
                    cands.append((length, u, cur, path))
        if not cands:
            break
        cands.sort(key=lambda c: c[0])
        used = set()
        did = 0
        for length, u, w, path in cands:
            if u in used or w in used or any(p in used for p in path) or len(g.adj[u]) < 3 or len(g.adj[w]) < 3:
                continue
            used.update([u, w] + path)
            mid = 0.5 * (g.P[u] + g.P[w])
            rr = max(g.Rin[u], g.Rin[w])
            rR = max(g.R[u], g.R[w])
            if x0 is not None and abs(float(mid[0]) - x0) <= 0.6 * rr:
                mid = np.array([x0, mid[1], mid[2]])
            for p in path:
                for y in list(g.adj[p]):
                    g.unlink(p, y)
            for y in list(g.adj[w]):
                g.unlink(w, y)
                if y != u and y not in path:
                    g.link(u, y)
            g.adj[u].discard(w)
            g.P[u] = mid
            g.R[u] = rR
            g.Rin[u] = rr
            if bvh is not None:
                hit = bvh.find_nearest(Vector(mid.tolist()))
                if hit[3] is not None:
                    g.Rin[u] = max(float(hit[3]), 0.6 * rR)
            did += 1
        merged += did
        if not did:
            break
    return merged


def choose_root(g, comp, mode='LOWEST', cursor=None, ground_band=0.08):
    """root node of a piece.
    LOWEST   things stand on the ground. The ground nodes are all nodes whose lowest point (z - inside radius) is within
             ground_band * (height of the piece) of the lowest point of the piece. One such node: the root is that node
             (tentacle base, tree trunk base, belly of a duck). Several (two feet, four paws, eight arms, a snake lying
             down): the node of the piece that is nearest to all of them (smallest largest distance along the centre
             line): the pelvis, the head hub of an octopus, the middle of a snake; not one foot.
    THICKEST the node with the largest inside radius.
    CURSOR   the node nearest to the 3D cursor."""
    cs = list(comp)
    Z = np.array([g.P[i][2] - g.Rin[i] for i in cs])
    if mode == 'CURSOR' and cursor is not None:
        d = [float(np.linalg.norm(g.P[i] - np.array(cursor))) for i in cs]
        return cs[int(np.argmin(d))]
    if mode == 'THICKEST':
        return cs[int(np.argmax([g.Rin[i] for i in cs]))]
    zmin = float(Z.min())
    zmax = max(g.P[i][2] + g.Rin[i] for i in cs)
    band = zmin + ground_band * max(zmax - zmin, 1e-9)
    S = [i for i, z in zip(cs, Z) if z <= band]
    if len(S) == 1:
        return S[0]
    # Review patch: a piece without junctions that lies on the ground (a snake, a scarf, a hose ring) has many ground nodes, and the node
    # "nearest to all of them" is its middle: the run was split into two chains rooted in the middle. A run is rooted at its LOWER END
    # (the snake's tail tip, as the truth chains do); a ring at its lowest node, where make_tree cuts it (one chain around the ring).
    deg = [len(g.adj[i]) for i in cs]
    if max(deg) <= 2:
        ends = [i for i, d in zip(cs, deg) if d == 1]
        pool = ends if len(ends) == 2 else cs
        return min(pool, key=lambda i: g.P[i][2] - g.Rin[i])
    if len(S) > 40:                       # keep the work small: the 40 lowest ground nodes are enough to find the centre
        S = sorted(S, key=lambda i: g.P[i][2] - g.Rin[i])[:40]
    D = [_dist_from(g, l, cs) for l in S]
    best, bkey = None, None
    for i in cs:
        ds = [d.get(i, 1e30) for d in D]
        key = (round(max(ds), 9), sum(ds))
        if bkey is None or key < bkey:
            best, bkey = i, key
    return best


class Tree:
    """rooted tree over a Graph: parent, children (ordered), through (the child that continues the chain)."""

    def __init__(self, g, root):
        self.g = g
        self.root = root
        n = len(g)
        self.parent = [-1] * n
        self.children = [[] for _ in range(n)]
        self.through = [-1] * n
        self.placed = set()      # round 2: exit nodes made by place_junctions
        self.mirror = None       # round 2: x of the mirror plane when the shape is mirror symmetric (through_child then ends a chain at a symmetric fork)
        self.stops = set()       # junctions where the chain ends because two mirror twins carry the same volume (both start new chains)

    def grow(self, k=1):
        for _ in range(k):
            self.parent.append(-1)
            self.children.append([])
            self.through.append(-1)

    def order(self):
        """nodes top-down (parents before children)."""
        out, stack = [], [self.root]
        while stack:
            u = stack.pop()
            out.append(u)
            stack.extend(reversed(self.children[u]))
        return out

    def insert_on_edge(self, u, v, t):
        """put a new node on the tree edge (u parent, v child) at fraction t; the through link follows."""
        g = self.g
        w = g.split_edge(u, v, t)
        self.grow()
        self.parent[w] = u
        self.parent[v] = w
        self.children[u] = [w if c == v else c for c in self.children[u]]
        self.children[w] = [v]
        if self.through[u] == v:
            self.through[u] = w
        self.through[w] = v
        return w


def make_tree(g, root):
    """shortest-path tree from root over the piece of root; edges not in the tree (cycles) are dropped from the
    graph. Returns the Tree."""
    T = Tree(g, root)
    # Review patch: a pure ring (every node has two neighbours) is cut AT the root, so the ring is one chain that starts at the root
    # and runs all the way round, instead of two chains from the root that meet on the far side.
    ring, seen, stack = True, {root}, [root]
    while stack and ring:
        u = stack.pop()
        if len(g.adj[u]) != 2:
            ring = False
        for v in g.adj[u]:
            if v not in seen:
                seen.add(v)
                stack.append(v)
    if ring and len(seen) > 2:
        g.unlink(root, max(g.adj[root], key=lambda v: g.P[v][2]))
    dist = {root: 0.0}
    par = {root: -1}
    h = [(0.0, root)]
    while h:
        d, u = heapq.heappop(h)
        if d > dist.get(u, 1e30):
            continue
        for v in g.adj[u]:
            nd = d + float(np.linalg.norm(g.P[u] - g.P[v]))
            if nd < dist.get(v, 1e30) - 1e-12:
                dist[v] = nd
                par[v] = u
                heapq.heappush(h, (nd, v))
    for v, u in par.items():
        if u >= 0:
            T.parent[v] = u
    for v, u in par.items():
        if u >= 0:
            T.children[u].append(v)
    # cut every non-tree edge of the piece (cycle closure)
    for v in list(par):
        for w in list(g.adj[v]):
            if T.parent[v] != w and T.parent[w] != v:
                g.unlink(v, w)
    for u in range(len(T.children)):
        T.children[u].sort(key=lambda c: c)
    return T


# ------------------------------------------------------------------------------------------------
# through child and junction placement
# ------------------------------------------------------------------------------------------------
def _unit(v):
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-12 else v * 0.0


def _subtree_length(T, u):
    g = T.g
    tot, stack = 0.0, [u]
    while stack:
        a = stack.pop()
        for c in T.children[a]:
            tot += float(np.linalg.norm(g.P[c] - g.P[a]))
            stack.append(c)
    return tot


def _walk_forward(T, start, length):
    """polyline of nodes from start following through links (computed on demand) for about `length` metres."""
    g = T.g
    out = [start]
    acc = 0.0
    cur = start
    while T.children[cur] and acc < length:
        nx = through_child(T, cur)
        if nx < 0:
            break
        acc += float(np.linalg.norm(g.P[nx] - g.P[cur]))
        out.append(nx)
        cur = nx
    return out


def _volume_beyond(T, j, c):
    """volume carried beyond the junction j along its child c: sum of (mean inside radius of the edge)^2 x edge length over the edge j->c
    and everything below c. Round 2: this is what decides which child continues the main chain (the head carries more than an ear)."""
    g = T.g
    tot, stack = 0.0, [(j, c)]
    while stack:
        a, b = stack.pop()
        r = 0.5 * (g.Rin[a] + g.Rin[b])
        tot += r * r * float(np.linalg.norm(g.P[b] - g.P[a]))
        for x in T.children[b]:
            stack.append((b, x))
    return tot


MIRROR_TWIN_RATIO = 0.7  # two children on opposite sides of the mirror plane whose volumes differ by less than this share are twins
STRAIGHT_BONUS = 0.25    # a straighter child wins only when volumes are within this share of each other (round 2; round 1 used thickness x (1 + cos))
FOLD_BACK_DEG = 120.0    # review patch: a child that turns back by more than this against the way in does not continue the chain (see through_child)


def through_child(T, j):
    """the child of j that continues the chain through j: the one that carries the most VOLUME beyond the junction (round 2).
    score = volume_beyond(child) * (1 + STRAIGHT_BONUS * max(0, cos(angle between the way in and the way out))); at the root there is no way in.
    Round 1 chose by the thickness of the child's first 3 radii and straightness: on the teddy the spine ran into an ear (thick, straight
    first stretch) instead of the head. Volume beyond the junction counts the whole head, ears included, and the head wins.
    Stored in T.through, so later changes of the tree do not flip it."""
    if j in T.stops:
        return -1
    if T.through[j] >= 0 and T.through[j] in T.children[j]:
        return T.through[j]
    ch = T.children[j]
    if len(ch) == 1:
        T.through[j] = ch[0]
        return ch[0]
    g = T.g
    rj = max(g.Rin[j], 1e-9)
    vol = {c: _volume_beyond(T, j, c) for c in ch}
    if T.mirror is not None and T.parent[j] >= 0:
        # Round 2: a symmetric fork (two children on opposite sides of the mirror plane that carry about the same volume: the two ears
        # of a head, the two horns, the two halves of a pelvis) ends the chain: neither twin is "the" continuation. Round 1 ran the spine into one ear.
        top = sorted(ch, key=lambda c: -vol[c])[:2]
        if len(top) == 2 and vol[top[1]] >= MIRROR_TWIN_RATIO * vol[top[0]]:
            fa, fb = [g.P[_walk_forward_plain(T, c, 3.0 * rj)[-1]] for c in top]
            dx = [float(fa[0] - T.mirror), float(fb[0] - T.mirror)]
            mir = np.array([2.0 * T.mirror - fa[0], fa[1], fa[2]])
            # twins: opposite sides, and the far point of one is the mirror image of the other (within one radius), so an arm is not the twin of the head
            if dx[0] * dx[1] < 0 and min(abs(dx[0]), abs(dx[1])) > 0.35 * rj and float(np.linalg.norm(mir - fb)) < 1.0 * rj:
                T.stops.add(j)
                return -1
    if T.parent[j] < 0:
        t = max(ch, key=lambda c: vol[c])
        T.through[j] = t
        return t
    # way in: from the node about one radius back along the parent line
    back, acc = T.parent[j], 0.0
    prev = j
    while T.parent[back] >= 0 and acc < 1.5 * rj:
        acc += float(np.linalg.norm(g.P[back] - g.P[prev]))
        prev, back = back, T.parent[back]
    din = _unit(g.P[j] - g.P[back])
    best, bs = ch[0], -1.0
    douts, side = {}, {}
    for c in ch:
        line = _walk_forward_plain(T, c, 3.0 * rj)
        far = line[-1] if len(line) > 1 else c
        douts[c] = _unit(g.P[far] - g.P[j])
        side[c] = T.mirror is not None and abs(float(g.P[far][0]) - T.mirror) > rj      # a side limb of a mirror symmetric shape (not on the mirror plane)
    # Review patch (round 2 review): a chain never folds back on itself. On a standing human figure (a held-out shape) place_junctions re-hung one leg
    # higher up the torso line; at that junction the leg (going down) carried more volume than the upper torso (going up), so the main chain turned
    # at the chest and ran down the leg: legs not paired, no hip, Puppet Pose found 2 limbs instead of 4. A child that turns back by more than
    # FOLD_BACK_DEG against the way in is only taken when every child does (side limbs of a mirror symmetric shape only, see below).
    # Only on the final tree (after place_junctions): applied while limbs were being re-hung it changed the parent lines and re-hung the giraffe's body on its neck.
    # Only side limbs of a symmetric shape are held back (a leg); a midline child may turn back (the giraffe's tree turns at the chest and runs back along the body).
    ok = ([c for c in ch if not (side[c] and float(din @ douts[c]) <= math.cos(math.radians(FOLD_BACK_DEG)))] or ch) if getattr(T, 'final', False) else ch
    for c in ok:
        sc = vol[c] * (1.0 + STRAIGHT_BONUS * max(0.0, float(din @ douts[c])))
        if sc > bs:
            best, bs = c, sc
    T.through[j] = best
    return best


def _walk_forward_plain(T, start, length):
    """like _walk_forward but follows the first child, so through_child is not called recursively."""
    g = T.g
    out, acc, cur = [start], 0.0, start
    while T.children[cur] and acc < length:
        nx = T.through[cur] if (T.through[cur] in T.children[cur]) else max(T.children[cur], key=lambda c: g.Rin[c])
        acc += float(np.linalg.norm(g.P[nx] - g.P[cur]))
        out.append(nx)
        cur = nx
    return out


def _chain_line(T, j, length):
    """the parent line of junction j: nodes back along through links to the chain start (at most `length`) and
    forward along through links (at most `length`). Returns list of node ids in order."""
    g = T.g
    back, acc, cur = [], 0.0, j
    while T.parent[cur] >= 0 and through_child(T, T.parent[cur]) == cur and acc < length:
        p = T.parent[cur]
        acc += float(np.linalg.norm(g.P[p] - g.P[cur]))
        back.append(p)
        cur = p
    fwd = _walk_forward(T, j, length)
    return list(reversed(back)) + fwd


def _nearest_on_polyline(g, line, q):
    """nearest point of the polyline `line` (node ids) to q: (distance, segment index, t, radius there)."""
    best = (1e30, 0, 0.0, 0.0)
    for k in range(len(line) - 1):
        a, b = g.P[line[k]], g.P[line[k + 1]]
        ab = b - a
        L2 = float(ab @ ab)
        t = 0.0 if L2 < 1e-30 else min(1.0, max(0.0, float((q - a) @ ab) / L2))
        d = float(np.linalg.norm(q - (a + ab * t)))
        if d < best[0]:
            r = g.Rin[line[k]] + (g.Rin[line[k + 1]] - g.Rin[line[k]]) * t
            best = (d, k, t, r)
    return best


def place_junctions(T, leave=1.0, snap=0.3, stats=None):
    """Weak point 1. For every junction j (a node with two or more children): the child c that is not the
    through child starts where it LEAVES the volume of its parent line, not at the hub.
      * the parent line = chain through j (back and forward, about 6 radii each side);
      * walk the child's centre line outward from j in steps of 0.2 radii; the first point Q whose distance to the
        parent line is >= `leave` * (inside radius of the parent line at the nearest point) is where the limb
        leaves the parent's volume;
      * the new attach point A = nearest point of the parent line to Q (snapped to an existing node of the line when
        closer than `snap` * radius, otherwise a node is inserted into the line);
      * the child's nodes inside the parent's volume are dropped, the child now runs A -> Q -> rest. Side branches
        of dropped nodes are re-attached to Q.
    A child that never leaves the volume (a stub) is left as it is. Returns the number of moved children."""
    g = T.g
    moved = 0
    placed = set()
    work = [u for u in T.order() if len(T.children[u]) >= 2]
    for j in work:
        if len(T.children[j]) < 2:
            continue
        t = through_child(T, j)
        rj = max(g.Rin[j], 1e-9)
        for c in [c for c in list(T.children[j]) if c != t and c not in placed]:
            line = _chain_line(T, j, 6.0 * rj)
            if len(line) < 2:
                continue
            # the child's centre line, walked from j
            cl = [j] + _walk_forward(T, c, 8.0 * rj)
            h = 0.2 * rj
            hit = None
            for k in range(len(cl) - 1):
                a, b = g.P[cl[k]], g.P[cl[k + 1]]
                L = float(np.linalg.norm(b - a))
                n = max(1, int(math.ceil(L / h)))
                for s in range(0 if k == 0 else 1, n + 1):
                    q = a + (b - a) * (s / n)
                    d, seg, tt, rp = _nearest_on_polyline(g, line, q)
                    if k == 0 and s == 0:
                        continue
                    if d >= leave * rp:
                        hit = (k, s / n, q, seg, tt)
                        break
                if hit:
                    break
            if hit is None:
                continue
            k, tq, q, seg, tt = hit
            # direction of the child just after it left the volume (over about 1.5 radii), and the attach point: where the
            # child's line, extended BACK from Q along that direction, comes closest to the parent line. For an oblique branch
            # the nearest point of the axis to Q lies above the real base by r / tan(angle); the extended line does not.
            ahead, accum, prevp = None, 0.0, q
            for m in range(k + 1, len(cl)):
                step = g.P[cl[m]] - prevp
                accum += float(np.linalg.norm(step))
                prevp = g.P[cl[m]]
                if accum >= 1.5 * rj:
                    ahead = prevp
                    break
            if ahead is None:
                ahead = prevp
            dvec = _unit(ahead - q)
            if float(np.linalg.norm(dvec)) > 0.5:
                best = None
                for ts in np.arange(0.0, 4.0 * rj, 0.1 * rj):
                    d2, seg2, tt2, rp2 = _nearest_on_polyline(g, line, q - dvec * ts)
                    if best is None or d2 < best[0]:
                        best = (d2, seg2, tt2, rp2)
                if best[0] < best[3]:         # the back-extended line really meets the parent's volume
                    seg, tt = best[1], best[2]
            # attach point on the parent line
            a_id, b_id = line[seg], line[seg + 1]
            seglen = float(np.linalg.norm(g.P[b_id] - g.P[a_id]))
            if tt * seglen <= snap * rj:
                A = a_id
            elif (1 - tt) * seglen <= snap * rj:
                A = b_id
            else:
                # the parent line goes top-down in the tree: a_id may be above or below b_id in the tree
                u, v = (a_id, b_id) if T.parent[b_id] == a_id else (b_id, a_id)
                t_uv = tt if u == a_id else 1.0 - tt
                A = T.insert_on_edge(u, v, t_uv)
            # Q: a node on the child's path at fraction tq of its segment cl[k] -> cl[k+1]
            if k == 0:
                u0, v0 = j, cl[1]
            else:
                u0, v0 = cl[k], cl[k + 1]
            if tq >= 0.999:
                Q = v0
            elif tq <= 0.001 and k > 0:
                Q = u0
            else:
                if T.parent[v0] != u0:
                    continue
                Q = T.insert_on_edge(u0, v0, tq)
            # drop the child nodes before Q (cl[1..k]), keep their side branches by hanging them on Q
            dropped = [x for x in cl[1:k + 1] if x != Q]
            if Q in dropped:
                continue
            for x in dropped:
                for side in list(T.children[x]):
                    if side in dropped or side == Q:
                        continue
                    T.parent[side] = Q
                    T.children[Q].append(side)
                    g.unlink(x, side)
                    g.link(Q, side)
                T.children[x] = []
            # unlink Q from its parent chain (dropped last node or j) and hang Q on A
            pq = T.parent[Q]
            if pq >= 0:
                T.children[pq] = [x for x in T.children[pq] if x != Q]
                g.unlink(pq, Q)
            T.children[j] = [x for x in T.children[j] if x != c]
            if c in dropped or c == pq:
                pass
            for x in dropped:
                T.parent[x] = -2           # dead
                for y in list(g.adj[x]):
                    g.unlink(x, y)
            T.parent[Q] = A
            T.children[A].append(Q)
            g.link(A, Q)
            if T.through[j] == c:
                T.through[j] = -1
            T.through[A] = T.through[A] if T.through[A] in T.children[A] else -1
            placed.add(Q)
            moved += 1
            if stats is not None:
                stats.setdefault('junction_moves', []).append((float(np.linalg.norm(g.P[A] - g.P[j])), rj))
    # Round 2: the through links were cached while the tree was still being re-hung (volumes beyond a junction change when limbs move): decide again on the final tree
    for i in range(len(T.through)):
        T.through[i] = -1
    T.stops.clear()
    T.final = True      # review patch: from here on through_child decides the chains of the rig (the fold-back rule applies only to these, not to the re-hanging above)
    T.placed = placed          # round 2: nodes where a child chain leaves its parent's volume (chains.py starts the limb there)
    return moved


# ------------------------------------------------------------------------------------------------
# the centre-line stage: Auto picks between the two methods
# ------------------------------------------------------------------------------------------------
def gather_world(objects):
    """world-space vertices and triangles of the evaluated objects (what the centre-line methods see)."""
    from . import skeleton_contract as SC
    return SC._gather(objects)


AUTO_PICK_DETAIL = 0.6   # review patch: Auto decides the method at this Detail (the operator's default)


def has_boundary(F):
    """True when the triangle mesh has boundary edges (an edge used by one triangle only): an open mesh (trousers, a boot, a hose cut open)."""
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    _u, cnt = np.unique(e, axis=0, return_counts=True)
    return bool((cnt == 1).any())


def centre_line(objects, shape='AUTO', detail=0.6, voxel_budget=6_000_000, voxel_max_ends=12, open_mesh=False):
    """raw centre-line graph. shape: 'AUTO', 'LIMBS' (contraction), 'BLOB' (voxel thinning). Returns (nodes, edges, info).
    AUTO (stage 2 version of the review's cross-check "d"):
      1. contraction runs first and its graph is joined as the tool will join it; E_c = its number of end points.
      2. a shape with more than `voxel_max_ends` ends is not a blob (trees, palms, squids): contraction is kept and voxel
         thinning is not even run (saves 10 to 30 s on a tree).
      3. otherwise voxel thinning runs too, E_v = its ends. It is taken only when it finds AT LEAST as many ends as contraction
         but not many more: E_c <= E_v <= E_c + max(3, 0.25 E_c). More ends = contraction lost a fat side lobe (rubber duck: 2 against 4);
         many more = voxel clutter on flat parts; fewer = contraction found everything and is the cleaner, cheaper graph (teddy 7 against 5).
         (Stage 1 rule "d": E_v <= 2 E_c + 4. It tied on the shell tree 74 against 74 and took the worse graph there.)
    The ends are counted on the graphs after join_pieces, so both are seen as the tool sees them.
    Review patch: the pick is made at the default Detail (AUTO_PICK_DETAIL) and the picked method then runs at the Detail asked for.
    Before, Detail changed the pick itself: the octopus lost all eight arms at Detail 0.2 (contraction pruned them, voxel thinning had
    "too many" ends) and the duck lost its wings at 0.9 (voxel thinning kept stubs, so contraction was taken). Cost: one more
    centre-line run when Detail is not the default."""
    # Round 2, point 4: the centre-line methods never prune harder than the default (0.6); Detail below it removes limbs by their size afterwards
    # (chains.prune_small_limbs). Before, Detail 0.2 pruned 6 radii spurs inside the methods and took the duck's wings and the teddy's arms.
    detail = max(detail, AUTO_PICK_DETAIL)
    if shape == 'AUTO' and abs(detail - AUTO_PICK_DETAIL) > 1e-6:
        t0 = time.perf_counter()
        _n, _e, pinfo = centre_line(objects, 'AUTO', AUTO_PICK_DETAIL, voxel_budget, voxel_max_ends, open_mesh)
        pick = pinfo['method']
        nodes, edges, info = centre_line(objects, pick, detail, voxel_budget, voxel_max_ends)
        info['auto'] = dict(pinfo.get('auto', {}), picked=pick, picked_at_detail=AUTO_PICK_DETAIL)
        info['timing']['auto_pick'] = time.perf_counter() - t0
        return nodes, edges, info
    info = {'timing': {}}
    res = {}
    if shape in ('AUTO', 'LIMBS'):
        from . import skeleton_contract as SC
        t0 = time.perf_counter()
        r = SC.skeletonize(objects, detail=detail, join=False)
        info['timing']['contract'] = time.perf_counter() - t0
        info['contract_steps'] = r['timing']
        res['LIMBS'] = (r['nodes'], r['edges'])
    ends = {}
    pick = shape
    if shape == 'AUTO':
        g = load_graph(*res['LIMBS'])
        join_pieces_raw(g)
        ends['LIMBS'] = g.ends()
        run_voxel = ends['LIMBS'] <= voxel_max_ends
        info['auto'] = {'ends_contract': ends['LIMBS'], 'voxel_run': run_voxel}
        pick = 'LIMBS'
    else:
        run_voxel = shape == 'BLOB'
    if run_voxel:
        from . import skeleton_voxel as SV
        t0 = time.perf_counter()
        dv = min(1.0, max(0.0, 0.75 + 0.625 * (detail - 0.6)))
        r = SV.skeletonize(objects, detail=dv, bridge=0, budget=voxel_budget)
        info['timing']['voxel'] = time.perf_counter() - t0
        info['voxel_steps'] = (r.get('meta') or {}).get('timing')
        info['voxel_size'] = float(((r.get('meta') or {}).get('stats') or {}).get('h', 0.0))   # noise level of the voxel graph
        res['BLOB'] = (r['nodes'], r['edges'])
        if shape == 'AUTO':
            g = load_graph(*res['BLOB'])
            join_pieces_raw(g)
            ends['BLOB'] = g.ends()
            lim = ends['LIMBS'] + max(3, 0.25 * ends['LIMBS'])
            # Round 2, point 5: on an OPEN mesh (boundary edges: trousers, a cut hose, a boot) contraction makes fans of ends at the open rims (trousers 11 ends for
            # 3), so "voxel thinning must find at least as many ends" is dropped: Blob is taken when it is not cluttered (not more than `lim`)
            low = 0 if open_mesh else ends['LIMBS']
            pick = 'BLOB' if low <= ends['BLOB'] <= lim else 'LIMBS'
            info['auto']['open_mesh'] = bool(open_mesh)
            info['auto'].update({'ends_voxel': ends['BLOB'], 'limit': lim, 'picked': pick})
    if shape == 'AUTO' and 'picked' not in info['auto']:
        info['auto']['picked'] = pick
    info['method'] = pick
    nodes, edges = res[pick]
    return nodes, edges, info


def join_pieces_raw(g):
    """join with the raw centre-line radius (no BVH needed): used only for the Auto end count."""
    g.Rin = list(g.R)
    return join_pieces(g)
