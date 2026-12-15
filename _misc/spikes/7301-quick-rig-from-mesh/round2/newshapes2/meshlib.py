"""meshlib.py - pure numpy helpers for the test-mesh builder (no bpy in here).

Purpose
    Build triangle meshes (tubes, ellipsoids, boxes) and the matching ground-truth
    centre-line graph ("Skel") from one set of construction data, so the truth is
    written from the design and never measured from the mesh.

Connects to
    build_meshes.py (imports this, runs inside Bforartists headless, does the voxel
    union / decimate / skin steps that need bpy and writes the .blend files),
    draw_pics.py and score.py (system Python, read the json that build_meshes writes).

Conventions
    Metres, Z up, character faces -Y, right handed. A mesh is (V, F): V float64 (n,3),
    F int64 (m,3) triangles, outward winding (checked by signed volume).

Limits
    Catmull-Rom is uniform, so control points should be spaced roughly evenly.
    Tube frames are parallel transport: no twist control except `ref_up`.
"""
import json
import numpy as np


# ----------------------------------------------------------------------------
# curves
# ----------------------------------------------------------------------------
def catmull(ctrl, per_seg=40, closed=False):
    """Uniform Catmull-Rom through ctrl (k,d). Returns (points (n,d), t (n,)) with t in [0,k-1]
    (closed: [0,k]). d may be 4 (x,y,z,radius): radius is then smoothed like the position."""
    P = np.asarray(ctrl, float)
    k = len(P)
    if closed:
        ext = np.vstack([P[-1:], P, P[:2]])
        nseg = k
    else:
        # phantom end points mirror the neighbour so the curve starts/ends straight
        ext = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
        nseg = k - 1
    out, ts = [], []
    u = np.linspace(0, 1, per_seg, endpoint=False)
    for s in range(nseg):
        p0, p1, p2, p3 = ext[s], ext[s + 1], ext[s + 2], ext[s + 3]
        uu = u[:, None]
        pts = 0.5 * ((2 * p1) + (-p0 + p2) * uu + (2 * p0 - 5 * p1 + 4 * p2 - p3) * uu ** 2
                     + (-p0 + 3 * p1 - 3 * p2 + p3) * uu ** 3)
        out.append(pts)
        ts.append(s + u)
    if not closed:
        out.append(P[-1:][None, 0, :])
        ts.append(np.array([nseg], float))
    return np.vstack(out), np.concatenate(ts)


def resample(points, spacing, closed=False, n=None):
    """Resample a dense polyline to equal arc length. Returns (points, frac) with frac = arc fraction in [0,1].
    Always keeps both ends (open) or wraps (closed, last != first)."""
    pts = np.asarray(points, float)
    if closed:
        pts = np.vstack([pts, pts[:1]])
    seg = np.linalg.norm(np.diff(pts[:, :3], axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    L = s[-1]
    if n is None:
        n = max(2, int(round(L / spacing)) + 1)
    if closed:
        n = max(3, int(round(L / spacing)))
        target = np.linspace(0, L, n, endpoint=False)
    else:
        target = np.linspace(0, L, n)
    res = np.stack([np.interp(target, s, pts[:, i]) for i in range(pts.shape[1])], axis=1)
    return res, target / L, L


# ----------------------------------------------------------------------------
# geometry helpers
# ----------------------------------------------------------------------------
def unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def frame_from_dir(d, up=(0, 0, 1)):
    """3x3 matrix with columns (dir, side, up2), right handed."""
    d = unit(d)
    up = np.asarray(up, float)
    if abs(np.dot(d, up)) > 0.98:
        up = np.array([0, 1.0, 0]) if abs(d[1]) < 0.9 else np.array([1.0, 0, 0])
    side = unit(np.cross(up, d))
    up2 = np.cross(d, side)
    return np.stack([d, side, up2], axis=1)


def join(parts):
    """Concatenate meshes (no welding)."""
    Vs, Fs, off = [], [], 0
    for V, F in parts:
        Vs.append(V)
        Fs.append(F + off)
        off += len(V)
    return np.vstack(Vs), np.vstack(Fs)


def transform(mesh, R=None, t=None, s=None):
    V, F = mesh
    V = V.copy()
    if s is not None:
        V = V * np.asarray(s, float)
    if R is not None:
        V = V @ np.asarray(R).T
    if t is not None:
        V = V + np.asarray(t, float)
    return V, F


def components(F, nv):
    """Label connected components (by shared vertices). Returns labels per vertex (0..k-1) and k."""
    lab = np.arange(nv)
    while True:
        m = np.minimum(np.minimum(lab[F[:, 0]], lab[F[:, 1]]), lab[F[:, 2]])
        new = lab.copy()
        for c in range(3):
            np.minimum.at(new, F[:, c], m)
        new = new[new]  # pointer jumping speeds up long chains
        if np.array_equal(new, lab):
            break
        lab = new
    uniq, inv = np.unique(lab, return_inverse=True)
    return inv, len(uniq)


def signed_volumes(V, F):
    """Signed volume per component of the (assumed closed) mesh. Returns (vols, face_comp)."""
    lab, k = components(F, len(V))
    fc = lab[F[:, 0]]
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    vol6 = np.einsum('ij,ij->i', a, np.cross(b, c))
    vols = np.bincount(fc, weights=vol6, minlength=k) / 6.0
    return vols, fc


def fix_orientation(mesh):
    """Flip components whose signed volume is negative (for closed shells)."""
    V, F = mesh
    vols, fc = signed_volumes(V, F)
    flip = vols[fc] < 0
    F = F.copy()
    F[flip] = F[flip][:, [0, 2, 1]]
    return V, F


def surface_area(mesh):
    V, F = mesh
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    return 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1).sum()


# ----------------------------------------------------------------------------
# primitives
# ----------------------------------------------------------------------------
def tube(pos, rad, sides=16, cap0='round', cap1='round', ref_up=None, exponent=2.0,
         ribs=None, cap_rings=4, closed=False):
    """Sweep a cross-section along a path.
    pos (n,3); rad (n,) round, or (n,2) = semi-axes (a along u, b along v).
    cap0/cap1: 'round' (hemisphere), 'flat' (fan), 'open'.
    ref_up: if given, u = up x tangent (keeps a flat ribbon level); else parallel transport.
    exponent: superellipse exponent (2 round, large = rounded box).
    ribs: (count, amplitude) radial modulation.  closed: torus-like loop (no caps)."""
    pos = np.asarray(pos, float)
    n = len(pos)
    rad = np.asarray(rad, float)
    if rad.ndim == 1:
        rad = np.stack([rad, rad], axis=1)
    if closed:
        T = unit(np.roll(pos, -1, axis=0) - np.roll(pos, 1, axis=0))
    else:
        T = np.zeros_like(pos)
        T[1:-1] = pos[2:] - pos[:-2]
        T[0] = pos[1] - pos[0]
        T[-1] = pos[-1] - pos[-2]
        T = unit(T)
    U = np.zeros_like(pos)
    Vv = np.zeros_like(pos)
    if ref_up is not None:
        up = np.asarray(ref_up, float)
        for i in range(n):
            u = np.cross(up, T[i])
            if np.linalg.norm(u) < 1e-6:
                u = U[i - 1] if i else np.array([1.0, 0, 0])
            U[i] = unit(u)
            Vv[i] = np.cross(T[i], U[i])
    else:
        t0 = T[0]
        seed = np.array([1.0, 0, 0]) if abs(t0[0]) < 0.9 else np.array([0, 1.0, 0])
        u = unit(np.cross(t0, seed))
        for i in range(n):
            if i:
                # parallel transport: remove the component along the new tangent
                u = u - T[i] * np.dot(u, T[i])
                u = unit(u)
            U[i] = u
            Vv[i] = np.cross(T[i], u)
    th = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    c, s = np.cos(th), np.sin(th)
    p = 2.0 / exponent
    cx = np.sign(c) * np.abs(c) ** p
    sy = np.sign(s) * np.abs(s) ** p
    mod = np.ones(sides)
    if ribs:
        mod = 1 + ribs[1] * np.cos(ribs[0] * th)

    def ring(i, scale=1.0, shift=0.0):
        a = rad[i, 0] * scale
        b = rad[i, 1] * scale
        return (pos[i] + T[i] * shift
                + (a * cx * mod)[:, None] * U[i] + (b * sy * mod)[:, None] * Vv[i])

    rings = [ring(i) for i in range(n)]
    verts = []
    cnt = 0
    layout = []  # list of ('ring', start) or ('apex', idx)

    def add_ring(r):
        nonlocal cnt
        st = cnt
        verts.append(r)
        cnt += sides
        return st

    def add_apex(pnt):
        nonlocal cnt
        verts.append(pnt[None, :])
        cnt += 1
        return cnt - 1

    seq = []  # sequence of items, each ('r', start) or ('a', idx)
    if cap0 != 'open' and not closed:
        if cap0 == 'round':
            h = rad[0].mean()
            seq.append(('a', add_apex(pos[0] - T[0] * h)))
            for j in range(cap_rings, 0, -1):
                phi = (j / (cap_rings + 1)) * (np.pi / 2)
                seq.append(('r', add_ring(ring(0, np.cos(phi), -np.sin(phi) * h))))
        else:
            seq.append(('a', add_apex(pos[0].copy())))
    for i in range(n):
        seq.append(('r', add_ring(rings[i])))
    if cap1 != 'open' and not closed:
        if cap1 == 'round':
            h = rad[-1].mean()
            for j in range(1, cap_rings + 1):
                phi = (j / (cap_rings + 1)) * (np.pi / 2)
                seq.append(('r', add_ring(ring(n - 1, np.cos(phi), np.sin(phi) * h))))
            seq.append(('a', add_apex(pos[-1] + T[-1] * h)))
        else:
            seq.append(('a', add_apex(pos[-1].copy())))
    if closed:
        seq.append(seq[0])  # wrap to the first ring (same vertices)
    V = np.vstack(verts)
    k = np.arange(sides)
    k1 = (k + 1) % sides
    faces = []
    for (ta, ia), (tb, ib) in zip(seq[:-1], seq[1:]):
        if ta == 'r' and tb == 'r':
            a0, a1, b1, b0 = ia + k, ia + k1, ib + k1, ib + k
            faces.append(np.stack([a0, a1, b1], 1))
            faces.append(np.stack([a0, b1, b0], 1))
        elif ta == 'a':   # apex then ring: (apex, b_{k+1}, b_k)
            faces.append(np.stack([np.full(sides, ia), ib + k1, ib + k], 1))
        else:             # ring then apex: (a_k, a_{k+1}, apex)
            faces.append(np.stack([ia + k, ia + k1, np.full(sides, ib)], 1))
    F = np.vstack(faces).astype(np.int64)
    mesh = (V, F)
    if closed:
        return fix_orientation(mesh)
    return mesh


def ellipsoid(center, radii, R=None, nlat=20, nlon=32):
    """Ellipsoid with semi-axes radii (rx,ry,rz) in local axes, rotated by R (3x3), moved to center."""
    th = np.linspace(0, 2 * np.pi, nlon, endpoint=False)
    lat = np.linspace(0, np.pi, nlat + 1)[1:-1]
    verts = [np.array([[0, 0, 1.0]])]
    for la in lat:
        verts.append(np.stack([np.sin(la) * np.cos(th), np.sin(la) * np.sin(th),
                               np.full(nlon, np.cos(la))], 1))
    verts.append(np.array([[0, 0, -1.0]]))
    V = np.vstack(verts) * np.asarray(radii, float)
    if R is not None:
        V = V @ np.asarray(R).T
    V = V + np.asarray(center, float)
    faces = []
    k = np.arange(nlon)
    k1 = (k + 1) % nlon
    faces.append(np.stack([np.zeros(nlon, int), 1 + k, 1 + k1], 1))
    for r in range(nlat - 2):
        a = 1 + r * nlon
        b = a + nlon
        faces.append(np.stack([a + k, b + k, b + k1], 1))
        faces.append(np.stack([a + k, b + k1, a + k1], 1))
    last = 1 + (nlat - 2) * nlon
    pole = len(V) - 1
    faces.append(np.stack([last + k, np.full(nlon, pole), last + k1], 1))
    return fix_orientation((V, np.vstack(faces).astype(np.int64)))


def lobe(p0, p1, r, **kw):
    """Prolate ellipsoid (balloon lobe) from p0 to p1 with circular section radius r."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    L = np.linalg.norm(p1 - p0)
    return ellipsoid((p0 + p1) / 2, (L / 2, r, r), frame_from_dir(p1 - p0), **kw)


def petal_disc(center, normal, R, thick, petals=10, amp=0.2):
    """Flat flower head: a lens-shaped disc whose outline has `petals` bumps."""
    m = ellipsoid((0, 0, 0), (1, 1, 1), nlat=16, nlon=40)
    V, F = m
    ang = np.arctan2(V[:, 1], V[:, 0])
    rr = R * (1 + amp * np.cos(petals * ang))
    V2 = np.stack([V[:, 0] * rr, V[:, 1] * rr, V[:, 2] * thick / 2], 1)
    Rm = frame_from_dir(normal)  # columns: dir, side, up2 ; local z -> dir
    Rz = np.stack([Rm[:, 1], Rm[:, 2], Rm[:, 0]], axis=1)
    V2 = V2 @ Rz.T + np.asarray(center, float)
    return V2, F


# ----------------------------------------------------------------------------
# smoothing (Taubin, volume preserving)
# ----------------------------------------------------------------------------
def taubin(V, F, iters=8, lam=0.5, mu=-0.53):
    e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    e = np.unique(np.sort(e, axis=1), axis=0)
    i = np.concatenate([e[:, 0], e[:, 1]])
    j = np.concatenate([e[:, 1], e[:, 0]])
    deg = np.bincount(i, minlength=len(V)).astype(float)
    deg[deg == 0] = 1
    V = V.copy()
    for _ in range(iters):
        for f in (lam, mu):
            acc = np.zeros_like(V)
            np.add.at(acc, i, V[j])
            V = V + f * (acc / deg[:, None] - V)
    return V


# ----------------------------------------------------------------------------
# ground truth skeleton
# ----------------------------------------------------------------------------
class Skel:
    """Centre-line graph built from construction data. See TRACK.md for the json format.
    add_chain() samples a Catmull-Rom path and stores both the graph nodes and the data the
    mesh builder needs (path positions and design radii) in self.paths[name]."""

    def __init__(self, name):
        self.name = name
        self.nodes = []   # [x,y,z,r]
        self.edges = []
        self.chains = []  # dicts: name, nodes (bones), path (dense), parent
        self.paths = {}   # name -> dict(pos, rad, idx)
        self.flat_nodes = set()
        self.skip_radius_check = set()
        self.skip_inside_check = set()

    def _find(self, name):
        for c in self.chains:
            if c['name'] == name:
                return c
        raise KeyError(name)

    def point_on(self, parent, frac):
        """position, unit tangent and node radius at arc fraction `frac` of a chain's path."""
        info = self.paths[parent]
        pos = info['pos']
        seg = np.linalg.norm(np.diff(pos, axis=0), axis=1)
        s = np.concatenate([[0], np.cumsum(seg)]) / seg.sum()
        i = int(np.argmin(np.abs(s - frac)))
        j = min(i + 1, len(pos) - 1)
        i0 = max(j - 1, 0)
        tan = unit(pos[j] - pos[i0])
        return pos[i].copy(), tan, self.nodes[info['idx'][i]][3], info['idx'][i]

    def add_chain(self, name, ctrl, radii, parent=None, at=None, spacing=0.02, bones=3,
                  closed=False, flat=False, node_radii=None, parent_node=None):
        """ctrl (k,3) control points, radii (k,) design radius at each control point.
        parent+at: the chain starts at the parent's node nearest arc fraction `at` (ctrl[0] is
        replaced by that node's position and that node is shared, which makes a branch point).
        bones: number of bones the artist wants for this chain (stored as bones+1 node ids).
        node_radii: optional override radius for the new nodes (default = design radii)."""
        ctrl = np.asarray(ctrl, float).copy()
        radii = np.asarray(radii, float)
        first_idx = None
        if parent is not None:
            if parent_node is not None:
                first_idx = parent_node
            else:
                _, _, _, first_idx = self.point_on(parent, at)
            ctrl[0] = np.array(self.nodes[first_idx][:3])
        pts, t = catmull(np.hstack([ctrl, radii[:, None]]), closed=closed)
        pts, frac, L = resample(pts, spacing, closed=closed)
        pos, rad = pts[:, :3], np.maximum(pts[:, 3], 1e-4)
        if parent is not None:
            pos[0] = ctrl[0]
        idx = []
        for i in range(len(pos)):
            if i == 0 and first_idx is not None:
                idx.append(first_idx)
                continue
            r = float(rad[i] if node_radii is None else np.interp(frac[i], np.linspace(0, 1, len(node_radii)), node_radii))
            self.nodes.append([float(pos[i, 0]), float(pos[i, 1]), float(pos[i, 2]), r])
            idx.append(len(self.nodes) - 1)
            if flat:
                self.flat_nodes.add(len(self.nodes) - 1)
        for a, b in zip(idx[:-1], idx[1:]):
            self.edges.append([a, b])
        if closed:
            self.edges.append([idx[-1], idx[0]])
        # bones: evenly by arc length, snapped to existing nodes
        nb = max(1, bones)
        sel = sorted(set(int(np.argmin(np.abs(frac - f))) for f in np.linspace(0, 1, nb + 1)))
        bone_nodes = [idx[i] for i in sel]
        if closed:
            bone_nodes = bone_nodes + [bone_nodes[0]]
        self.chains.append({'name': name, 'nodes': bone_nodes, 'path': list(idx), 'parent': parent,
                            'closed': closed})
        self.paths[name] = {'pos': pos, 'rad': rad, 'idx': idx, 'length': L}
        return name

    def shift(self, d):
        d = np.asarray(d, float)
        for n in self.nodes:
            n[0] += d[0]
            n[1] += d[1]
            n[2] += d[2]
        for p in self.paths.values():
            p['pos'] = p['pos'] + d

    def to_json(self, path, extra=None):
        data = {'name': self.name, 'nodes': self.nodes, 'edges': self.edges,
                'chains': [{'name': c['name'], 'nodes': c['nodes'], 'parent': c['parent'], 'path': c['path']}
                           for c in self.chains],
                'flat_nodes': sorted(self.flat_nodes),
                'skip_radius_check': sorted(self.skip_radius_check),
                'skip_inside_check': sorted(self.skip_inside_check)}
        if extra:
            data.update(extra)
        with open(path, 'w') as f:
            json.dump(data, f)
        return data
