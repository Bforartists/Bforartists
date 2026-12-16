# SPDX-License-Identifier: GPL-2.0-or-later
"""pieces.py - rigs for assemblies of separate rigid parts (chair, lamp, robot arm): one bone per part, joints at the contacts (round 2, point 5).

Purpose
    A lamp, a chair or a robot arm is not a limb shape: every part is a rigid solid and moves as a whole, and the places where parts touch are the
    joints. The centre-line methods (limbs, blob) give these shapes bones that cut across parts (round 1: 21 bones for the 4 of the lamp, the rigid
    weights followed the wrong bone for several parts, follow 0.09). Here the bones come from the parts themselves:
      detect        is the selection an assembly? (3 or more closed shells that touch, as one connected group)
      build         one bone per shell; a bone starts at the contact point with the shell it hangs on (the joint), runs to the far end of its own shell;
                    the first shell is the root; unconnected parent links keep the offsets; shells that touch nothing of the group get a bone under `root`
    Result: bones as dicts like chains.make_bones (parents before children), and `vertex_bone` (index of the bone per vertex of the concatenated meshes)
    for build.bind_pieces (weight 1 on that bone).
    Connection: pipeline.analyse calls detect() before the centre line is computed; ops.py chooses rigid weights for such a result.

Invariants / limits
    * A shell = a connected piece of the mesh (graph.face_shells, shared vertices). Two objects that overlap or touch are two shells.
    * Closed = every edge of the shell is used by two triangles. Open tubes that grow into each other (a tree made of loose tubes) are NOT an assembly.
    * Touching = the shells' triangle boxes overlap when each is grown by 0.5 % of the size of the whole shape (graph.touching_shells).
    * Root: the one shell that stands on the ground (within 1 % of the size of the lowest point); when several do (four chair legs) the shell that touches
      most others (the seat). A first version took the most-touched shell always: overlapping hinges give the lamp's upper arm four contacts, and posing the
      lower arm moved the base with it.
    * The contact point is the mean of the midpoints of the closest vertex pairs (within the smallest distance + 1 % of the size): for overlapping hinge
      cylinders it lies in the overlap, for two boxes face to face it lies in the middle of the touching face.
    * At most MAX_SHELLS shells (graph.touching_shells refuses more); a shape with more is left to the centre-line methods.
"""
import numpy as np

from . import graph as G

MIN_SHELLS = 3
MAX_SHELLS = 40
TOUCH_EPS = 0.005        # of the size of the shape (box diagonal)
GAP_THIN = 0.35          # two shells also count as touching when their closest vertices are nearer than this share of the thinner shell's smallest box side
                         # (measured: chair legs 0.28 of the seat's thickness away from it, robot hand block 0.18 from the forearm block, the chair's back and
                         # its far legs 1.25 and more; overlap-only testing left four of six chair parts and the robot's hand loose)


def _closed_shells(F, face_label, labels):
    """True per label when every edge of the shell's triangles is used exactly twice."""
    out = {}
    for l in labels:
        T = F[face_label == l]
        e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
        _u, cnt = np.unique(e, axis=0, return_counts=True)
        out[int(l)] = bool((cnt == 2).all())
    return out


def _components(labels, pairs):
    parent = {int(l): int(l) for l in labels}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b in pairs:
        parent[find(int(a))] = find(int(b))
    groups = {}
    for l in labels:
        groups.setdefault(find(int(l)), []).append(int(l))
    return sorted(groups.values(), key=lambda g: -len(g))


def _near_pairs(V, vert_label, labels, thin):
    """pairs of shells whose closest vertices are nearer than GAP_THIN x the thinner shell's smallest box side (vertex distance, a little more than the
    true surface distance on flat faces)."""
    from mathutils.kdtree import KDTree
    pts = {l: V[vert_label == l] for l in labels}
    trees = {}
    for l in labels:
        kd = KDTree(len(pts[l]))
        for i, p in enumerate(pts[l]):
            kd.insert(p.tolist(), i)
        kd.balance()
        trees[l] = kd
    out = set()
    for i, a in enumerate(labels):
        sa = pts[a][::max(1, len(pts[a]) // 400)]
        for b in labels[i + 1:]:
            lim = GAP_THIN * min(thin[a], thin[b])
            if any(trees[b].find(p.tolist())[2] <= lim for p in sa):
                out.add((a, b))
    return out


def detect(V, F, diag, forced=False):
    """None when the meshes are not an assembly, else a dict(face_label, labels, touch, closed, group): `group` = the labels of the biggest
    connected group of touching shells. forced=True (Shape: Separate Pieces) accepts any number of shells and open ones."""
    face_label = G.face_shells(F, len(V))
    labels = [int(l) for l in np.unique(face_label)]
    if len(labels) > MAX_SHELLS or len(labels) < (2 if forced else MIN_SHELLS):
        return None
    closed = _closed_shells(F, face_label, labels)
    eps = {l: TOUCH_EPS * diag for l in labels}
    touch = G.touching_shells(V, F, face_label, eps)
    if touch is None:
        return None
    vert_label = -np.ones(len(V), int)
    for k in range(3):
        vert_label[F[:, k]] = face_label
    thin = {l: max(float(np.sort(V[vert_label == l].max(0) - V[vert_label == l].min(0))[0]), 1e-6) for l in labels}
    touch = set(touch) | _near_pairs(V, vert_label, labels, thin)
    groups = _components(labels, touch)
    group = groups[0]
    if forced:
        return dict(face_label=face_label, labels=labels, touch=touch, closed=closed, group=group, groups=groups)
    if len(group) < MIN_SHELLS or not all(closed[l] for l in group):
        return None
    nf = len(face_label)
    if float(np.isin(face_label, group).sum()) < 0.6 * nf:
        return None
    return dict(face_label=face_label, labels=labels, touch=touch, closed=closed, group=group, groups=groups)


def _contact(Va, Vb, diag):
    """contact point of two shells (vertex arrays): mean midpoint of the closest vertex pairs within (smallest distance + 1 % of the size)."""
    from mathutils.kdtree import KDTree
    sa = Va if len(Va) <= 2500 else Va[np.random.default_rng(1).choice(len(Va), 2500, replace=False)]
    kd = KDTree(len(Vb))
    for i, p in enumerate(Vb):
        kd.insert(p.tolist(), i)
    kd.balance()
    near = []
    for p in sa:
        co, idx, d = kd.find(p.tolist())
        near.append((d, p, np.array(co)))
    dmin = min(n[0] for n in near)
    sel = [(p + c) * 0.5 for d, p, c in near if d <= dmin + 0.01 * diag]
    return np.mean(sel, axis=0), dmin


def build(V, F, det, diag, parts, root_mode='LOWEST', cursor=None):
    """bones and the bone of every vertex. parts = [(object name, first vertex, vertex count)] of the concatenated meshes (for the bone names).
    Returns (bones, vertex_bone, info)."""
    face_label = det['face_label']
    vert_label = -np.ones(len(V), int)
    for k in range(3):
        vert_label[F[:, k]] = face_label
    labels = det['group'] if len(det['groups']) == 1 else [l for g in det['groups'] for l in g]
    verts = {l: np.where(vert_label == l)[0] for l in labels}
    cen = {l: V[verts[l]].mean(0) for l in labels}
    zlow = {l: float(V[verts[l]][:, 2].min()) for l in labels}
    vol = {l: float(np.prod(np.maximum(V[verts[l]].max(0) - V[verts[l]].min(0), 1e-9))) for l in labels}
    adj = {l: set() for l in labels}
    for a, b in det['touch']:
        if a in adj and b in adj:
            adj[a].add(b)
            adj[b].add(a)
    bones, bone_of = [], {}
    comps = _components(labels, [(a, b) for a in adj for b in adj[a]])
    multi = len(comps) > 1
    zmin = float(V[:, 2].min())
    if multi:
        big = comps[0]
        cx, cy = np.mean([cen[l][:2] for l in big], axis=0)
        r0 = 0.02 * diag
        bones.append(dict(name='root', head=np.array([cx, cy, zmin]), tail=np.array([cx, cy, zmin + r0]), rh=r0, rt=r0, parent=-1, connect=False,
                          chain=-1, jh=('top', 'h'), jt=('top', 't'), piece=-1))

    def name_of(l):
        vi = int(verts[l][0])
        for nm, v0, n in parts:
            if v0 <= vi < v0 + n:
                same = [m for m in labels if v0 <= int(verts[m][0]) < v0 + n]
                return nm if len(same) == 1 else '%s.%03d' % (nm, same.index(l) + 1)
        return 'piece'

    for comp in comps:
        degs = {l: len(adj[l]) for l in comp}
        if root_mode == 'CURSOR' and cursor is not None:
            root = min(comp, key=lambda l: float(np.linalg.norm(cen[l] - np.array(cursor))))
        elif root_mode == 'THICKEST':
            root = max(comp, key=lambda l: vol[l])
        else:
            zl = min(zlow[l] for l in comp)
            lows = [l for l in comp if zlow[l] <= zl + 0.01 * diag]
            if len(lows) == 1:
                root = lows[0]                                       # one part stands on the ground (lamp base, robot base): it is the root
            else:
                root = max(comp, key=lambda l: (degs[l], vol[l]))    # several parts on the ground (four chair legs): the hub that carries them (the seat)
        order, seen, parent_of, contact = [root], {root}, {root: None}, {}
        i = 0
        while i < len(order):
            u = order[i]
            i += 1
            for v in sorted(adj[u], key=lambda m: -vol[m]):
                if v not in seen:
                    seen.add(v)
                    parent_of[v] = u
                    order.append(v)
        for l in order:
            X = V[verts[l]]
            p = parent_of[l]
            if p is None:
                head = np.array([cen[l][0], cen[l][1], zlow[l]])
                top = V[verts[l]][:, 2].max()
                direction = np.array([0.0, 0.0, 1.0])
                ext = float(top - zlow[l])
            else:
                head, _d = _contact(V[verts[p]], X, diag)
                d = cen[l] - head
                if np.linalg.norm(d) < 0.02 * diag:       # the contact is at the middle of the part: use its longest axis, pointing away from the parent
                    w, vec = np.linalg.eigh(np.cov((X - X.mean(0)).T))
                    d = vec[:, -1]
                    if float(d @ (cen[l] - cen[p])) < 0:
                        d = -d
                direction = d / max(float(np.linalg.norm(d)), 1e-12)
                ext = float(((X - head) @ direction).max())
            ext = max(ext, 0.03 * diag)
            tail = head + direction * ext
            perp = X - head
            perp = perp - np.outer(perp @ direction, direction)
            rad = max(float(np.sqrt((perp * perp).sum(1).mean())) * 0.5, 1e-4)
            idx = len(bones)
            bone_of[l] = idx
            bones.append(dict(name=name_of(l), head=head, tail=tail, rh=rad, rt=rad, rh_w=rad, parent=(bone_of[p] if p is not None else (0 if multi else -1)),
                              connect=False, chain=idx, jh=('p', l, 'h'), jt=('p', l, 't'), piece=comps.index(comp)))
    vb = -np.ones(len(V), int)
    for l in labels:
        vb[verts[l]] = bone_of[l]
    # shells that are not in `labels` (a forced run leaves nothing out; a detected run leaves the shells outside the group): the nearest bone's shell
    if (vb < 0).any():
        from . import weights as W
        left = np.where(vb < 0)[0]
        nb = W.nearest_bone(V[left], [b for b in bones if b['name'] != 'root' or len(bones) == 1] or bones)
        names = [b for b in bones if b['name'] != 'root' or len(bones) == 1] or bones
        idx_of = {id(b): i for i, b in enumerate(bones)}
        vb[left] = [idx_of[id(names[k])] for k in nb]
    info = dict(shells=len(labels), groups=len(comps), contacts=sum(len(a) for a in adj.values()) // 2, root=bones[0]['name'] if not multi else 'root')
    return bones, vb, info
