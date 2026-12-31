# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Guesses for a dropped limb when the target is not one clean skin.

The kit asks in this order, the first that answers wins:
  1. a socket under the cursor
  2. tree_guess      the object hierarchy: a limb made of many rigid pieces under a tree of objects (empties included):
                     joints go to named nodes
  3. mesh finder     limb.find_limb on the mesh under the cursor; group_guess when the target is several meshes that
                     belong together
  4. shape_guess     the long axis of the target's shape, its ends and its strongest bend, and the proportions of the
                     limb along it
  5. default_guess   nothing under the cursor: the default shape of the limb at the drop point, facing the view
Every function returns a Guess dict (or None):
  kind        "tree" | "group" | "shape" | "default"
  text        a plain sentence for the header ("guessed from the object tree")
  confidence  0..1; only the answers of a socket or of the mesh finder on a clean single skin may build without
              correction by hand
  joints      [(name, world position, arc length)]  the landmarks of the limb, the same shape limb.find_limb gives
  points, radii  the centre line the joints were read from (for the preview and the envelopes)
  targets     the mesh objects the limb is built for (drawn white; rigid parenting takes them)
  notes       what was measured (names matched, distances, why a fallback)
No UI, no GPU.

Why a module of its own: the limb finder measures ONE mesh; these guesses read other things (object names and parents, a
fused copy of several meshes, the bounding shape).
"""
import math
import re
import numpy as np
import bpy
from bpy.app.translations import pgettext_rpt as rpt_
from mathutils import Vector

from . import tube
from . import limb
from . import proxy

# The only name list of the kit, English, a HINT: a node whose name contains the word is a candidate for the landmark.
# shoulder, upper arm, bicep, elbow, forearm, wrist, hand | hip, thigh, knee, shin, ankle, foot
NAME_WORDS = {
    "arm": dict(shoulder=("shoulder",), shoulder2=("upper arm", "upperarm", "bicep", "biceps"),
                elbow=("elbow",), elbow2=("forearm", "fore arm"),
                wrist=("wrist",), wrist2=("hand",), hand=("hand",)),
    "leg": dict(hip=("hip", "thigh", "upper leg", "upperleg"), hip2=("thigh",), knee=("knee",),
                knee2=("shin", "calf", "lower leg"),
                ankle=("ankle",), ankle2=("foot",), hand=("foot",)),
}
CHAIN_NAMES = {"arm": ("shoulder", "elbow", "wrist"), "leg": ("hip", "knee", "ankle")}
# a tree with fewer meshes is a body with a piece or two: the mesh finder and the group guess handle it
MIN_TREE_MESHES = 3
# pivots count as information when their spread is more than this share of the tree's size
PIVOT_SPREAD = 0.02


# --------------------------------------------------------------------------------------------- the object tree
def _norm(name):
    return re.sub(r"\.\d+$", "", name).replace("_", " ").replace("-", " ").lower()


def _bbox(obj):
    """(lo, hi) of the world bounding box of an object (from its own bound box: no modifiers evaluated, a cheap read)"""
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    return (Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
            Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))))


def tree_of(obj):
    """
    -> dict(root, nodes, meshes, empties) for the tree of objects `obj` hangs in (the topmost ancestor and everything
    below it). Only empties and meshes are nodes: an armature (a rig of the kit, or any other) is not a joint of a
    mechanical limb, so a body that a rig deforms (and so is parented to) is not taken for a tree.
    """
    root = obj
    while root.parent is not None and root.parent.type in ('EMPTY', 'MESH'):
        root = root.parent
    nodes = [root] + [n for n in root.children_recursive if n.type in ('EMPTY', 'MESH')]
    nodes = [n for n in nodes if n.visible_get() or n.type == 'EMPTY'] if bpy.context.view_layer else nodes
    return dict(root=root, nodes=nodes, meshes=[n for n in nodes if n.type == 'MESH'],
                empties=[n for n in nodes if n.type == 'EMPTY'])


def tree_applicable(obj):
    """
    True when the limb should be guessed from the tree: at least MIN_TREE_MESHES meshes and at least one empty (a joint
    node). A body with eyes or a shirt as child meshes has no empties: the mesh finder measures it.
    """
    t = tree_of(obj)
    return len(t["meshes"]) >= MIN_TREE_MESHES and len(t["empties"]) >= 1


def _subtree(node, nodes):
    s = {node}
    for n in node.children_recursive:
        s.add(n)
    return [n for n in nodes if n in s]


def _union_bbox(objs):
    lo = Vector((1e30,) * 3)
    hi = Vector((-1e30,) * 3)
    for o in objs:
        a, b = _bbox(o)
        lo = Vector((min(lo.x, a.x), min(lo.y, a.y), min(lo.z, a.z)))
        hi = Vector((max(hi.x, b.x), max(hi.y, b.y), max(hi.z, b.z)))
    return lo, hi


def node_positions(tree):
    """
    world position of every node of the tree -> (dict name -> Vector, how). how says where the positions come from:
    "pivots" when the pivots of the empties differ (a real joint hierarchy), else "pieces" (every pivot sits on the same
    point, as in files exported from a scene graph with the geometry baked: the pivots say nothing, so a node is where
    its own pieces are: the centre of the meshes directly under it, else of the meshes below it).
    """
    meshes = tree["meshes"]
    lo, hi = _union_bbox(meshes)
    diag = max((hi - lo).length, 1e-6)
    ts = [n.matrix_world.translation.copy() for n in tree["nodes"]]
    a = Vector((min(t.x for t in ts), min(t.y for t in ts), min(t.z for t in ts)))
    b = Vector((max(t.x for t in ts), max(t.y for t in ts), max(t.z for t in ts)))
    if (b - a).length > PIVOT_SPREAD * diag:
        return {n.name: n.matrix_world.translation.copy() for n in tree["nodes"]}, "pivots"
    pos = {}
    for n in tree["nodes"]:
        own = [n] if n.type == 'MESH' else [c for c in n.children if c.type == 'MESH']
        if not own:
            own = [m for m in _subtree(n, tree["nodes"]) if m.type == 'MESH']
        if own:
            l, h = _union_bbox(own)
            pos[n.name] = (l + h) / 2
        else:
            pos[n.name] = n.matrix_world.translation.copy()
    return pos, "pieces"


def _pick(nodes, words, taken=()):
    """
    the best candidate node for a landmark: names that contain a word; exact word first, then "joint" in the name,
    empties over meshes, shortest name
    """
    best = None
    for n in nodes:
        if n in taken:
            continue
        nm = _norm(n.name)
        if not any(w in nm for w in words):
            continue
        exact = any(nm == w for w in words)
        key = (0 if exact else 1, 0 if "joint" in nm else 1, 0 if n.type == 'EMPTY' else 1, len(nm))
        if best is None or key < best[0]:
            best = (key, n)
    return None if best is None else best[1]


def _far_point(tree, node, origin):
    """
    the end of the pieces below `node` that lies farthest from `origin`: the centre of the farthest piece pushed out
    to the middle of its far corner
    """
    pieces = [m for m in _subtree(node, tree["nodes"]) if m.type == 'MESH']
    best, bd = None, -1.0
    for m in pieces:
        lo, hi = _bbox(m)
        c = (lo + hi) / 2
        for cx in (lo.x, hi.x):
            for cy in (lo.y, hi.y):
                for cz in (lo.z, hi.z):
                    p = Vector((cx, cy, cz))
                    d = (p - origin).length
                    if d > bd:
                        bd, best = d, (c + p) / 2
    return best


def _radius_of_pieces(pieces):
    """a limb radius from the pieces: half of the mean of the two smaller bounding-box sides, median over the pieces"""
    r = []
    for m in pieces:
        lo, hi = _bbox(m)
        d = sorted([hi.x - lo.x, hi.y - lo.y, hi.z - lo.z])
        r.append(0.25 * (d[0] + d[1]))
    return float(np.median(r)) if r else 0.03


def _own_meshes(node):
    """
    the meshes that are the node's own pieces: the node itself when it is a mesh, else the meshes directly under
    it
    """
    return [node] if node.type == 'MESH' else [c for c in node.children if c.type == 'MESH']


def _mesh_points(objs, cap=4000):
    """world-space vertices of the meshes (numpy, strided to about `cap` points in all)"""
    total = sum(len(o.data.vertices) for o in objs)
    stride = max(1, total // cap)
    out = []
    for o in objs:
        n = len(o.data.vertices)
        if n == 0:
            continue
        c = np.empty(n * 3, np.float32)
        o.data.vertices.foreach_get("co", c)
        M = np.array(o.matrix_world)
        out.append(c.reshape(n, 3)[::stride].astype(np.float64) @ M[:3, :3].T + M[:3, 3])
    return np.concatenate(out) if out else np.zeros((0, 3))


def seam_point(a_objs, b_objs, frac=0.03):
    """
    The place where two groups of pieces meet: the nearest `frac` of each side's vertices to the other side, averaged
    (the middle of where they come closest).
    -> (point, gap) with gap the largest of those nearest distances, or (None, None) when a side has no vertices.
    """
    from mathutils import kdtree
    A_, B_ = _mesh_points(a_objs), _mesh_points(b_objs)
    if len(A_) < 5 or len(B_) < 5:
        return None, None

    def near(P, Q):
        kd = kdtree.KDTree(len(Q))
        for i, q in enumerate(Q):
            kd.insert(q, i)
        kd.balance()
        dd = np.array([kd.find(p)[2] for p in P])
        k = max(5, int(frac * len(P)))
        idx = np.argsort(dd)[:k]
        return P[idx].mean(axis=0), float(dd[idx].max())
    ca, da = near(A_, B_)
    cb, db = near(B_, A_)
    return Vector((ca + cb) / 2), max(da, db)


def _end_seams(tree, nodes_by_role, pos, p0, p1, p2, hand):
    """
    The end joints of a chain of named nodes are not at the centre of the node's own piece but where that piece
    meets its neighbour. The root joint (a shoulder disc) goes to the seam between the root node's own pieces and
    the pieces of the first segment; the last joint (a wrist) to the seam between the last node's pieces and the
    pieces below the hand node. The joint in the middle (an elbow hinge) stays at the centre of its own piece. A
    seam is used only when the two sides touch (gap under 15 % of the chain). -> (p0, p2, notes)
    """
    notes = {}
    L = max((p1 - p0).length + (p2 - p1).length, 1e-6)
    u = (p1 - p0).normalized()
    root_node, last_node = nodes_by_role[0], nodes_by_role[2]
    mid_own = set(_own_meshes(nodes_by_role[1]))
    A0 = _own_meshes(root_node)
    seg = []
    for m in tree["meshes"]:
        if m in A0 or m in mid_own:
            continue
        lo, hi = _bbox(m)
        t = ((lo + hi) / 2 - p0).dot(u)
        if 0.1 * (p1 - p0).length < t < 0.8 * (p1 - p0).length:
            seg.append(m)
    if A0 and seg:
        sp, gap = seam_point(A0, seg)
        if sp is not None and gap <= 0.15 * L:
            notes["root_seam_mm_from_node"] = round((sp - p0).length * 1000, 1)
            p0 = sp
    if hand is not None and hand is not last_node and hand not in last_node.children_recursive:
        below = [m for m in _subtree(hand, tree["nodes"]) if m.type == 'MESH']
        Alast = [m for m in _subtree(last_node, tree["nodes"]) if m.type == 'MESH' and m not in below]
        if Alast and below:
            sp, gap = seam_point(Alast, below)
            if sp is not None and gap <= 0.15 * L:
                notes["last_seam_mm_from_node"] = round((sp - p2).length * 1000, 1)
                p2 = sp
    return p0, p2, notes


def tree_guess(obj, variant, depsgraph=None, hit_point=None):
    """
    Joints from the object tree `obj` hangs in. Names first (the word list above), proportions along the longest chain
    otherwise. -> Guess or None.
    """
    if variant not in NAME_WORDS:
        return None
    tree = tree_of(obj)
    if len(tree["meshes"]) < MIN_TREE_MESHES:
        return None
    pos, how = node_positions(tree)
    nodes = tree["nodes"]
    W = NAME_WORDS[variant]
    first, mid, last = CHAIN_NAMES[variant]
    landmarks = tube.SPECS[variant]["landmarks"]
    chosen, used_fallback = {}, []
    taken = []
    for key, k2 in ((first, first + "2"), (mid, mid + "2"), (last, last + "2")):
        n = _pick(nodes, W[key], taken)
        fb = False
        if n is None and k2 in W:
            n = _pick(nodes, W[k2], taken)
            fb = n is not None
        if n is not None:
            taken.append(n)
            chosen[key] = n
            if fb:
                used_fallback.append(key)
    notes = dict(positions_from=how, pivots_distinct=(how == "pivots"), matched={k: v.name for k, v in chosen.items()},
                 fallback_words=used_fallback, tree_root=tree["root"].name, nodes=len(nodes),
                 meshes=len(tree["meshes"]))
    joints = None
    conf = 0.0
    if len(chosen) == 3:
        p0, p1, p2 = (pos[chosen[k].name] for k in (first, mid, last))
        if (p1 - p0).length > 1e-4 and (p2 - p1).length > 1e-4 and (p2 - p0).length > 0.5 * ((p1 - p0).length):
            hand = _pick(nodes, W["hand"], [])
            below = hand if hand is not None else chosen[last]
            roles = (chosen[first], chosen[mid], chosen[last])
            p0, p2, seam_notes = _end_seams(tree, roles, pos, p0, p1, p2, hand)
            notes.update(seam_notes)
            tip = _far_point(tree, below, p2)
            if tip is None or (tip - p2).length < 1e-4:
                tip = p2 + (p2 - p1).normalized() * (0.3 * (p2 - p1).length)
            pts = [p0, p1, p2, tip]
            names = landmarks
            arc = tube._arc(pts)
            joints = [(n_, pts[i], arc[i]) for i, n_ in enumerate(names)]
            conf = 0.9 if not used_fallback else 0.7
            notes["tip_from"] = below.name
    if joints is None and depsgraph is not None and tree["meshes"]:
        # names give fewer than three landmarks: the shape of the tree's pieces (principal axis, ends, bend) instead
        # of proportions along the hierarchy, which starts at the centre of all pieces when no node has a joint name
        g = shape_guess(depsgraph, tree["meshes"], variant, hit_point)
        if g is not None:
            g["notes"].update(notes)
            g["notes"]["fallback"] = "shape of the tree's pieces (fewer than three joint names)"
            g["kind"] = "tree"
            g["text"] = rpt_("guessed from the object tree (shape of its pieces: please check)")
            g["tree_root"] = tree["root"].name
            return g
    if joints is None:
        # proportions along the longest chain: the path from the root to the node farthest from it, through the parents
        rootp = pos[tree["root"].name]
        far = max(nodes, key=lambda n: (pos[n.name] - rootp).length)
        path = []
        n = far
        while n is not None:
            path.append(n)
            if n == tree["root"]:
                break
            n = n.parent
        path = path[::-1]
        pts = [pos[n.name] for n in path]
        clean = [pts[0]]
        for p in pts[1:]:
            if (p - clean[-1]).length > 0.01 * max((pts[-1] - pts[0]).length, 1e-6):
                clean.append(p)
        if len(clean) < 2:
            return None
        arc = tube._arc(clean)
        r = _radius_of_pieces(tree["meshes"])
        fs = limb.FINDERS[variant]
        plan, _bends = tube.plan_joints(clean, arc, [r] * len(clean), tube.SPECS[variant], fs["hand_frac"],
                                        fs["elbow_frac"], use_bends=not limb.is_leg(variant))
        joints = [(n_, tube.point_at(clean, arc, sv), sv) for n_, sv in plan]
        conf = 0.5
        notes["chain"] = [n.name for n in path]
    pts = [j[1] for j in joints]
    arc = tube._arc(pts)
    r = _radius_of_pieces([m for m in tree["meshes"]])
    j2, hinted = limb.apply_bend_hint(list(joints), tube.SPECS[variant]["elbows"],
                                      hint=Vector(limb.FINDERS[variant]["bend_hint"]))
    joints = j2
    pts = [j[1] for j in joints]
    arc = tube._arc(pts)
    how_read = rpt_("joint names") if conf >= 0.7 else rpt_("chain proportions: please check")
    text = rpt_("guessed from the object tree (%s)") % how_read
    return dict(kind="tree", text=text, confidence=conf, joints=joints, points=pts, radii=[r] * len(pts),
                targets=list(tree["meshes"]), notes=notes, hinted=hinted, length=arc[-1], root_end="tree",
                tree_root=tree["root"].name)


# --------------------------------------------------------------------------------------------- a group of meshes
def group_of(obj, gap_frac=0.02, depsgraph=None):
    """
    the meshes that belong with `obj`: its parent and child meshes (the tree), and meshes in a shared collection whose
    bounding boxes touch the group's (closer than gap_frac of the group's size)
    """
    tree = tree_of(obj)
    grp = [m for m in tree["meshes"]]
    if obj not in grp:
        grp.append(obj)
    changed = True
    colls = set(c for o in grp for c in o.users_collection)
    cand = [m for c in colls for m in c.objects if m.type == 'MESH' and m.visible_get() and m not in grp]
    while changed:
        changed = False
        lo, hi = _union_bbox(grp)
        gap = gap_frac * (hi - lo).length
        for m in list(cand):
            a, b = _bbox(m)
            if all(a[i] <= hi[i] + gap and b[i] >= lo[i] - gap for i in range(3)):
                grp.append(m)
                cand.remove(m)
                changed = True
    return grp


def world_points(depsgraph, objs, cap=60000):
    """evaluated vertex positions of the objects in world space (numpy, strided to about `cap` points in all)"""
    total = sum(len(o.data.vertices) for o in objs)
    stride = max(1, total // cap)
    out = []
    for o in objs:
        ev = o.evaluated_get(depsgraph)
        me = ev.to_mesh()
        try:
            n = len(me.vertices)
            c = np.empty(n * 3, np.float32)
            me.vertices.foreach_get("co", c)
        finally:
            ev.to_mesh_clear()
        M = np.array(o.matrix_world)
        out.append(c.reshape(n, 3)[::stride].astype(np.float64) @ M[:3, :3].T + M[:3, 3])
    return np.concatenate(out) if out else np.zeros((0, 3))


# A bar of square section (the arm of a block figure or a robot) has its vertices at its corners only, often just at its
# two ends. Read from them it looks wider than the round limb of its size, or has too few places to read at all
BOX_ALIGNED = 0.985          # a face turned less than about 10 degrees from a side of the box lies on it
BOX_SIDE_SHARE = 0.75        # of the area around the bar lies on its four sides (bevels aside); a round tube: a half
BOX_SECTION = 0.5            # the narrow side of the section against the wide one, at the least (a board is flatter)
BOX_SLENDER = 2.5            # length against width, at the least (an upper arm of a block figure; a crate is stouter)
# a bar is modelled with few vertices; above this a mesh is not searched for one, so that a drag stays quick
BOX_MAX_VERTS = 5000
BOX_BULGE = 1.5              # half widths off the middle a corner may lie (a figure has a body between its hands)
BOX_LINE = 0.22              # width to length (standard deviations) up to which several bars are the pieces of one limb


def _box_bar(co, normals, areas):
    """
    One connected piece: the points of the round tube that fits in it, when it is a straight bar of four sides, at least
    BOX_SLENDER times as long as wide (a cube, a crate, a wall and a board are not). Else None.
    """
    if len(areas) < 4:
        return None
    u = normals[areas.argmax()]
    across = np.abs(normals @ u) < 0.2
    if not across.any():
        return None
    v = normals[across][areas[across].argmax()]
    v = v - u * (v @ u)
    v = v / np.linalg.norm(v)
    axes = np.stack([u, v, np.cross(u, v)])
    local = co @ axes.T
    long = int(np.ptp(local, axis=0).argmax())
    a, b = [i for i in range(3) if i != long]
    facing = normals @ axes.T
    around = np.abs(facing[:, long]) < 0.5
    sides = [around & (sign * facing[:, i] > BOX_ALIGNED) for i in (a, b) for sign in (1.0, -1.0)]
    if not all(s.any() for s in sides) or sum(areas[s].sum() for s in sides) < BOX_SIDE_SHARE * areas[around].sum():
        return None
    t = local[:, long]
    t0, length = float(t.min()), float(np.ptp(t))
    section = local[:, (a, b)]
    ends = []
    for sel in (t <= t0 + 0.1 * length, t >= t0 + 0.9 * length):
        lo, hi = section[sel].min(axis=0), section[sel].max(axis=0)
        width = hi - lo
        if width.min() < BOX_SECTION * width.max() or length < BOX_SLENDER * width.max():
            return None
        ends.append(((lo + hi) / 2, float(width.sum()) / 4, width / 2))
    (c0, r0, w0), (c1, r1, w1) = ends
    along = ((t - t0) / length)[:, None]
    if (np.abs(section - (c0 + (c1 - c0) * along)) > BOX_BULGE * (w0 + (w1 - w0) * along)).any():
        return None
    # as many rings as two to each slice the shape is read in
    f = np.linspace(0.0, 1.0, 81)[:, None]
    w = np.linspace(0.0, 2.0 * math.pi, 20, endpoint=False)
    ring = np.zeros((len(f), len(w), 3))
    radius = r0 + (r1 - r0) * f
    ring[:, :, long] = t0 + length * f
    ring[:, :, a] = c0[0] + (c1[0] - c0[0]) * f + radius * np.cos(w)
    ring[:, :, b] = c0[1] + (c1[1] - c0[1]) * f + radius * np.sin(w)
    return ring.reshape(-1, 3) @ axes


def _one_line(bars):
    """True when the bars follow each other as the pieces of one limb: not side by side as two legs, not apart as the
    two arms of a figure"""
    P = np.concatenate([bar for bar, _o in bars])
    P = P - P.mean(axis=0)
    _u, s, vt = np.linalg.svd(P, full_matrices=False)
    thinnest = min(float(np.ptp(bar @ vt[1])) for bar, _o in bars)
    return s[1] <= BOX_LINE * s[0] and float(np.diff(np.sort(P @ vt[0])).max()) <= 2.0 * thinnest


def shape_points(depsgraph, objs, hit_point=None):
    """
    What shape_guess reads -> (points, the objects they are of, True for one bar alone). When the targets are bars of
    square section and nothing else: the points of the round tubes in them, of the bar at the hit point alone when they
    are not the pieces of one limb. Else world_points.
    """
    bars = []
    for o in objs:
        ev = o.evaluated_get(depsgraph)
        me = ev.to_mesh()
        try:
            co, tris = proxy.read_mesh_arrays(me) if len(me.vertices) <= BOX_MAX_VERTS else ((), ())
        finally:
            ev.to_mesh_clear()
        if not len(tris):
            return world_points(depsgraph, objs), objs, False
        M = np.array(o.matrix_world)
        co = co @ M[:3, :3].T + M[:3, 3]
        cross = np.cross(co[tris[:, 1]] - co[tris[:, 0]], co[tris[:, 2]] - co[tris[:, 0]])
        double = np.linalg.norm(cross, axis=1)
        normals = cross / np.maximum(double, 1e-30)[:, None]
        of = limb._pieces(len(co), limb._edges_of(tris))
        # sorted once by piece: a mesh may have thousands
        count = np.arange(1, int(of.max()) + 1)
        points = np.argsort(of, kind="stable")
        faces = np.argsort(of[tris[:, 0]], kind="stable")
        faces = faces[double[faces] > 0.0]
        for p_, f in zip(np.split(points, np.searchsorted(of[points], count)),
                         np.split(faces, np.searchsorted(of[tris[faces, 0]], count))):
            bar = _box_bar(co[p_], normals[f], double[f] / 2)
            if bar is None:
                # a tube has far more points than most pieces: a buckle or a watch on a round arm would outweigh the arm
                return world_points(depsgraph, objs), objs, False
            bars.append((bar, o))
    if len(bars) > 1 and hit_point is not None and not _one_line(bars):
        bars = [min(bars, key=lambda b: float(np.linalg.norm(b[0] - np.array(hit_point), axis=1).min()))]
        objs = [bars[0][1]]
    return np.concatenate([bar for bar, _o in bars]), objs, len(bars) == 1


def group_guess(depsgraph, objs, variant, hit_point, max_radius=0.12, fused=None):
    """
    The limb measured on a fused proxy of the group (limb.find_limb on a voxel proxy of all the meshes joined in world
    space) -> Guess or None. The joined copy is a temporary object, removed before returning.
    fused: a dict that keeps the measured copy per group for the length of a drag (the limb depends on the point, the
    copy does not).
    """
    if variant not in limb.FINDERS or limb.FINDERS[variant]["kind"] != "limb" or len(objs) < 2:
        return None
    names = ("fused", tuple(sorted(o.name for o in objs)))
    cache = fused.get(names) if fused is not None else None
    if cache is None:
        cache = _fused_cache(depsgraph, objs)
        if fused is not None:
            fused[names] = cache
    return _find_in_fused(cache, objs, variant, hit_point, max_radius)


def _fused_cache(depsgraph, objs):
    """limb.LimbCache of a voxel proxy of all the meshes joined in world space"""
    import bmesh
    scene = bpy.context.scene
    me = bpy.data.meshes.new("bfa_group_tmp")
    bm = bmesh.new()
    try:
        for o in objs:
            ev = o.evaluated_get(depsgraph)
            m2 = bpy.data.meshes.new_from_object(ev)
            m2.transform(o.matrix_world)
            bm.from_mesh(m2)
            bpy.data.meshes.remove(m2)
        bm.to_mesh(me)
    finally:
        bm.free()
    ob = bpy.data.objects.new("bfa_group_tmp", me)
    scene.collection.objects.link(ob)
    try:
        bpy.context.view_layer.update()
        return limb.LimbCache(bpy.context.evaluated_depsgraph_get(), ob, proxy="always")
    finally:
        scene.collection.objects.unlink(ob)
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)
        bpy.context.view_layer.update()


def _find_in_fused(cache, objs, variant, hit_point, max_radius):
    """the limb under hit_point on the fused copy -> Guess or None"""
    fs = limb.finder_spec(variant)
    sf, sl = cache.seed_near(hit_point)
    tried = []
    ext = float((cache.co.max(axis=0) - cache.co.min(axis=0)).max())
    for mr in (max_radius, 0.3, 0.6, 1.2):
        t = limb.find_limb(cache, sf, sl, part=variant, max_radius=mr, fspec=fs)
        tried.append((mr, t.get("ok"), t.get("reason")))
        if t.get("ok"):
            text = rpt_("guessed from the group of %d meshes (a fused copy measured)") % len(objs)
            info = cache.proxy_info
            proxy = info and dict(verts=info["verts"], voxel=info["voxel"])
            return dict(kind="group", text=text, confidence=0.6, joints=list(t["joints"]),
                        points=[Vector(p) for p in t["points"]], radii=list(t["radii"]), targets=list(objs),
                        notes=dict(meshes=[o.name for o in objs], proxy=proxy, radius_limit=mr, tried=tried,
                                   extent=ext),
                        hinted=t.get("hinted", False), length=t["length"], root_end=t.get("root_end", ""))
    return None


# --------------------------------------------------------------------------------------------- the overall shape
def refine_middle_joint(plan, arc, rad, fs, spec):
    """
    The elbow of the shape guess. A bend far from the limb's proportions (such as one in the middle of an upper
    arm) is not taken for the elbow. The bend counts when it lies within 10 % of the root-to-wrist length of where
    the proportions put the elbow. Otherwise the elbow goes to the thick run nearest the proportion: the point of
    the window (30 to 80 % of root-to-wrist) where the radius is largest relative to the window's median (a joint
    is a bulge between two thin shafts), if it is 15 % above that median; else to the proportion itself.
    -> (plan, note)
    """
    if spec["elbows"] != 1 or len(plan) < 4:
        return plan, "unchanged"
    s_w = plan[2][1]
    s_prop = fs["elbow_frac"] * s_w
    s_e = plan[1][1]
    if abs(s_e - s_prop) <= 0.10 * s_w:
        return plan, "bend kept (%.0f %% of root-to-wrist from the proportion)" % (100 * abs(s_e - s_prop) / s_w)
    idx = [i for i, a in enumerate(arc) if 0.3 * s_w <= a <= 0.8 * s_w and i < len(rad)]
    if len(idx) < 3:
        return plan, "unchanged"
    med = float(np.median([rad[i] for i in idx]))
    # candidates: interior local maxima of the radius (a joint is a bulge between two thinner shafts), 15 % above the
    # window's median; the one nearest the proportion wins
    cands = [i for i in idx[1:-1] if rad[i] >= rad[i - 1] and rad[i] >= rad[i + 1] and rad[i] >= 1.15 * med]
    if cands:
        best = min(cands, key=lambda i: abs(arc[i] - s_prop))
        s_new = arc[best]
        why = "thick run (radius %.2f of the window's median) nearest the proportion" % (rad[best] / med)
    else:
        s_new, why = s_prop, "the asset's proportion (no bulge in the window)"
    note = "bend at %.2f m dropped (%.2f m from the proportion); %s" % (s_e, abs(s_e - s_prop), why)
    return [plan[0], (plan[1][0], s_new)] + list(plan[2:]), note


def shape_guess(depsgraph, objs, variant, hit_point=None, flip=False):
    """
    The long axis of the target's shape (principal axis of its vertices), its two ends, the centre line from the
    middle of slices along the axis, the strongest bend, and the limb's proportions along it. The root end is the
    thicker end (the shoulder is thicker than the wrist), or the end nearest to the drop point when the drop was
    within a third of the length of it. -> Guess or None.
    """
    if variant not in tube.SPECS or not objs:
        return None
    P, objs, boxes = shape_points(depsgraph, objs, hit_point)
    if len(P) < 20:
        return None
    ctr = P.mean(axis=0)
    _u, _s, vt = np.linalg.svd(P[::max(1, len(P) // 6000)] - ctr, full_matrices=False)
    ax = vt[0]
    if ax[2] < 0 and abs(ax[2]) > 0.3:
        ax = -ax                                      # a stable sign: up is the positive end where it matters
    t = (P - ctr) @ ax
    t0, t1 = float(np.percentile(t, 0.5)), float(np.percentile(t, 99.5))
    L = t1 - t0
    if L < 1e-4:
        return None
    nb = 40
    edges = np.linspace(t0, t1, nb + 1)
    cen, rad, ok = [], [], []
    for i in range(nb):
        sel = (t >= edges[i]) & (t <= edges[i + 1])
        if sel.sum() >= 3:
            q = P[sel]
            c = q.mean(axis=0)
            cen.append(c)
            rad.append(float(np.percentile(np.linalg.norm((q - c) - np.outer((q - c) @ ax, ax), axis=1), 80)))
            ok.append(True)
        else:
            cen.append(None)
            rad.append(0.0)
            ok.append(False)
    idx = [i for i in range(nb) if ok[i]]
    if len(idx) < 4:
        return None
    for i in range(nb):
        if not ok[i]:
            lo_i = max([j for j in idx if j < i], default=idx[0])
            hi_i = min([j for j in idx if j > i], default=idx[-1])
            w = 0.5 if hi_i == lo_i else (i - lo_i) / (hi_i - lo_i)
            cen[i] = Vector(cen[lo_i]).lerp(Vector(cen[hi_i]), w) if lo_i != hi_i else Vector(cen[lo_i])
            rad[i] = rad[lo_i] if lo_i == hi_i else rad[lo_i] * (1 - w) + rad[hi_i] * w
    pts = [Vector(c) for c in cen]
    k = max(2, nb // 5)
    thick_lo, thick_hi = float(np.mean(rad[:k])), float(np.mean(rad[-k:]))
    root_low = thick_lo >= thick_hi
    why = "the thicker end is the root"
    if hit_point is not None:
        dlo, dhi = (pts[0] - hit_point).length, (pts[-1] - hit_point).length
        if min(dlo, dhi) < L / 3.0:
            root_low = dlo <= dhi
            why = "the end nearest to the drop point is the root"
    if flip:
        root_low = not root_low
    if not root_low:
        pts, rad = pts[::-1], rad[::-1]
    arc = tube._arc(pts)
    spec = tube.SPECS[variant]
    fs = limb.finder_spec(variant)
    plan, bends = tube.plan_joints(pts, arc, rad, spec, fs["hand_frac"], fs["elbow_frac"],
                                   use_bends=not limb.is_leg(variant))
    plan, elbow_note = refine_middle_joint(plan, arc, rad, fs, spec)
    joints = [(n, tube.point_at(pts, arc, s), s) for n, s in plan]
    joints, hinted = limb.apply_bend_hint(joints, spec["elbows"], hint=Vector(fs["bend_hint"]))
    lo_b, hi_b = P.min(axis=0), P.max(axis=0)
    spread = float(_s[1] / max(_s[0], 1e-9))          # whether the target is long and thin at all
    notes = dict(spread=round(spread, 3), boxes=boxes, middle_joint=elbow_note, axis=[round(float(x), 3) for x in ax],
                 length=round(L, 3), root=why, bends=bends, objects=[o.name for o in objs],
                 extent=[round(float(x), 3) for x in (hi_b - lo_b)])
    return dict(kind="shape", text=rpt_("guessed from the shape: please check"), confidence=0.4, joints=joints,
                points=pts, radii=[max(r, 0.004) for r in rad], targets=list(objs), notes=notes, hinted=hinted,
                length=arc[-1], root_end="thicker end" if "thicker" in why else "drop point")


# --------------------------------------------------------------------------------------------- nothing under the cursor
def default_guess(variant, point, right, up, size, targets=()):
    """
    The default shape of a limb at `point`, lying in the view plane: it leaves the point along `right` (an arm; a leg
    goes along -up), `size` metres long for an arm of 0.70 m. Joints from the limb's proportions, the bend toward `up`
    (a leg: toward `right`). A spine has no default shape unless its asset stores one (made_default).
    """
    right, up = Vector(right).normalized(), Vector(up).normalized()
    made = made_default(variant, point, right, up, size, targets)
    if made is not None:
        return made
    L = limb.FINDERS.get(variant, limb.ARM)["length_expected"] * size / 0.70
    if limb.preset_of(variant) == "spine":
        return None
    d = right if not limb.is_leg(variant) else -up
    pts = [Vector(point) + d * (L * i / 10.0) for i in range(11)]
    arc = tube._arc(pts)
    fs = limb.finder_spec(variant)
    plan, _b = tube.plan_joints(pts, arc, [0.035 * size / 0.70] * 11, tube.SPECS[variant],
                                fs["hand_frac"], fs["elbow_frac"], use_bends=False)
    joints = [(n, tube.point_at(pts, arc, s), s) for n, s in plan]
    joints, hinted = limb.apply_bend_hint(joints, tube.SPECS[variant]["elbows"],
                                          hint=(up if not limb.is_leg(variant) else right))
    text = rpt_("nothing found under the cursor: the asset's default shape, please place it")
    return dict(kind="default", text=text, confidence=0.1, joints=joints, points=pts, radii=[0.035 * size / 0.70] * 11,
                targets=list(targets), notes=dict(length=L), hinted=hinted, length=arc[-1], root_end="drop point")


def made_default(variant, point, right, up, size, targets=()):
    """
    The default shape of an asset made from the artist's own bones: its OWN joints (the rest shape in its asset
    data), root at `point`, going along `right` (a leg: down), bending toward `up`, scaled so that its length is
    the asset's rest length times size / 0.70 (the view or the thickness under the cursor decides `size`, the
    asset's proportions never do). None for an asset with no stored rest shape (the shipped ones use the
    proportions above).
    """
    from . import contract
    r = contract.REG.get(variant)
    cv = r["variant"] if r else None
    if not cv or not cv.get("rest") or len(cv["rest"]) < 3:
        return None
    R = [Vector(p) for p in cv["rest"]]
    k = size / 0.70
    axis = R[-1] - R[0]
    axis = axis.normalized() if axis.length > 1e-9 else Vector((1, 0, 0))
    perps = [(p - R[0]) - axis * (p - R[0]).dot(axis) for p in R]
    ref = max(perps, key=lambda v: v.length)
    leg = limb.is_leg(variant)
    d, u = (-up, right) if leg else (right, up)
    joints, pts, arc = [], [], [0.0]
    ids = cv.get("joint_ids") or [j["id"] for j in r["variant"]["joints"]]
    prev = None
    for i, p in enumerate(R):
        along = (p - R[0]).dot(axis) * k
        off = perps[i].length * (1.0 if (ref.length < 1e-9 or perps[i].dot(ref) >= 0.0) else -1.0) * k
        q = Vector(point) + d * along + u * off
        pts.append(q)
        if prev is not None:
            arc.append(arc[-1] + (q - prev).length)
        prev = q
    joints = [(ids[i], pts[i], arc[i]) for i in range(len(pts))]
    fs = limb.FINDERS.get(variant, limb.ARM)
    rad = 0.5 * fs["radius_max"] * k
    return dict(kind="default", text=rpt_("the asset's own shape at the cursor: please place it"), confidence=0.1,
                joints=joints, points=pts, radii=[rad] * len(pts), targets=list(targets), notes=dict(length=arc[-1]),
                hinted=False, length=arc[-1], root_end="drop point")
