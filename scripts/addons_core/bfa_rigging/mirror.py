# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
The armature's own X-Axis Mirror option applied to armature assets, Mirror to Other Side, and removing a built asset.

The mirror plane is what the program's X-Axis Mirror uses, the armature's own X = 0, on a 3D and on a flat character
alike. Where the model stands beside that plane the mirrored limb would miss it, so the other side's asset is read from
the mesh, as a drop reads one (partner_for), and only where no limb is read it stays the plain mirror. From then on a
handle moved on one side puts its twin at the exact mirror, as the stock option does with bones; a pair fitted beside
the plane keeps the distance it was fitted with (_apart).

A model whose object is turned against the armature has its middle plane across the object's own X, not the armature's.
Its assets carry part["across"]: that plane's normal in armature space, and once two of them are a pair also the
plane's distance from the armature's origin. Every mirroring of the pair goes through that one plane (mirrored), so
moving the mesh later changes nothing. Built assets keep it on their collection (PLANE). Without it, on straight models
and in files that stored none, the armature's X is the mirror.

A figure may be made of separate objects, one per body part. The object of the dropped limb then says nothing about the
figure's middle: _figure takes it from a waiting spine or from the trunk piece at the limb's root, and the twin is read
from the pieces on the other side or not made at all.

Twins: two assets that mirror each other carry each other's uid in part["twin"]. While the option is on, a handle moved
on one moves its counterpart, and Remove takes both.
"""
import json
import math
import os

import bpy
import numpy as np
from bpy.app.translations import pgettext_iface as iface_, pgettext_rpt as rpt_
from mathutils import Vector

from . import session as A
from . import attach
from . import build as build_part
from . import contract as C
from . import drop
from . import limb

# a figure of separate objects (one per body part). Its limb object's box says nothing about the figure's middle: it
# is a piece when this share of its surface lies within PIECE_REACH of the limb's length of the limb
PIECE_SHARE = 0.8
PIECE_REACH = 0.3
# the trunk of such a figure is looked for this close to the limb's root, in shares of the limb's length
TRUNK_REACH = 0.35
# only part of a piece is read at times. An object this thin (its second size by its first), no longer than
# PIECE_LONGEST limbs and with nothing beside the limb is one limb all the same. A slim character with its arms down is
# as thin, but has another limb beside this one
PIECE_THIN = 0.22
# nothing longer than this many limbs is a piece of a figure (a floor, a backdrop)
PIECE_LONGEST = 4.0
# nor anything as thin as this share of its size (a floor again)
PIECE_FLAT = 0.02
# object's session_uid -> (key, points spread over its surface in its own space): read once per drop search, not per
# mouse move
_piece_points = {}
# what _gathered found last: one list, asked again at every mouse move of a drag
_family = {}
# a limb whose joints lie closer than this share of its length to the plane is on the middle and has no other side
MIDDLE_SHARE = 0.08
# the custom property of a built asset's collection that keeps part["across"] in the file
PLANE = "bfa_rigging_mirror"


def on():
    rig = A.rig_of()
    return rig is not None and bool(rig.data.use_mirror_x)


def twin_of(p):
    return A.part(p.get("twin")) if p is not None and p.get("twin") is not None else None


def reflect(rig, pos, centre=0.0):
    local = rig.matrix_world.inverted() @ Vector(pos)
    local.x = 2.0 * centre - local.x
    return rig.matrix_world @ local


def _world_normal(rig, across):
    return (rig.matrix_world.to_3x3() @ Vector(across[:3])).normalized()


def mirrored(rig, pos, across=None, centre=0.0):
    """`pos` in the mirror of a pair: the plane `across` (part["across"]; without a distance it goes through the
    armature's origin), else the armature's X at `centre`"""
    if across is None:
        return reflect(rig, pos, centre)
    normal = _world_normal(rig, across)
    far = (Vector(pos) - rig.matrix_world.translation).dot(normal) - (across[3] if len(across) > 3 else 0.0)
    return Vector(pos) - normal * (2.0 * far)


def model_across(rig, meshes):
    """the normal (armature space) of the middle plane of a model turned against the armature, its object's X; None
    where that is the armature's X"""
    if rig is None or not _is_turned(rig, meshes):
        return None
    normal = (rig.matrix_world.to_3x3().inverted() @ meshes[0].matrix_world.to_3x3().col[0]).normalized()
    return None if abs(normal.x) > math.cos(math.radians(1.0)) else tuple(normal)


def _follows(rig, across, lines):
    """True when the lines from a point to its counterpart run along the normal of `across` better than along the
    armature's X. An object can be turned while its mesh stands straight, so the object's turn alone does not tell"""
    def astray(normal):
        return sum((d - normal * d.dot(normal)).length for d in lines)

    return astray(_world_normal(rig, across)) < astray(_world_normal(rig, (1.0, 0.0, 0.0)))


def _frame(rig, p, q):
    """the one mirror a pair uses, onto both: the plane stored with them, else half way between their joints across
    the model's normal, else (None) the armature's X"""
    across = next((a["across"] for a in (p, q) if len(a.get("across") or ()) > 3), None)
    if across is None:
        normal = p.get("across") or q.get("across")
        if normal is None:
            return
        names = p["joint_names"]
        other = names[::-1] if bool(p.get("turned")) != bool(q.get("turned")) else names
        pairs = [(p["pos"][a], q["pos"][b]) for a, b in zip(names, other) if b in q["pos"]]
        if pairs and _follows(rig, normal, [b - a for a, b in pairs]):
            way = _world_normal(rig, normal)
            far = sum(((a + b) / 2 - rig.matrix_world.translation).dot(way) for a, b in pairs) / len(pairs)
            across = (*normal[:3], far)
    for a in (p, q):
        if across is None:
            a.pop("across", None)
        else:
            a["across"] = tuple(across)


def _other_name(name):
    if name.endswith("_L"):
        return name[:-2] + "_R"
    if name.endswith("_R"):
        return name[:-2] + "_L"
    return name


def follow(p, name):
    """the twin's handle goes where the mirror puts the one that was just moved"""
    if not on():
        return
    q = twin_of(p)
    if q is None:
        _socket_pair(p, name)
        return
    other = name if name in q["pos"] else _other_name(name)
    if other not in q["pos"]:
        return
    names = q["joint_names"]
    if other in names and bool(p.get("turned")) != bool(q.get("turned")):
        # only one of the two was turned by Flip Root (the twin is built, or the mirror was off): the joint in the
        # mirrored place has the name from the other end. By name the twin's shoulder would be put on its hand
        other = names[len(names) - 1 - names.index(other)]
    q["pos"][other] = mirrored(A.rig_of(), p["pos"][name], p.get("across"))
    # a fitted pair: the plain mirror would take the twin's joint out of its limb at the first touch
    if name in (p.get("apart") or {}):
        q["pos"][other] += p["apart"][name]
    q["moved"].add(other)
    A.sync_part(q)


def _apart(rig, p, q):
    """remembers on both assets of a pair that stands beside the mirror plane how far each joint is from the exact mirror
    of its counterpart (world space)"""
    for a, b in ((p, q), (q, p)):
        a["apart"] = {n: b["pos"][n] - mirrored(rig, a["pos"][n], a.get("across")) for n in a["joint_names"]
                      if n in b["pos"]}


def _socket_pair(p, name):
    """the left and right socket of one asset (a spine's shoulders, its hips) are a pair too: with X-Axis Mirror the
    other one follows, and with it what is linked to it (the root of a limb dropped there)"""
    if not (name.startswith("sock_") and name[-2:] in ("_L", "_R")):
        return
    other = name[:-1] + ("R" if name[-1] == "L" else "L")
    # both picked and moved: each goes where the drag puts it
    if other not in p["pos"] or (p["uid"], other) in A.ADJ.get("selected", ()):
        return
    rig = A.rig_of()
    across = p.get("across")
    if across is not None and _follows(rig, across, [p["pos0"][other] - p["pos0"][name]]):
        # a turned model: the plane half way between the two sockets, across the model's own normal
        middle = (p["pos0"][name] + p["pos0"][other]) / 2 - rig.matrix_world.translation
        plane = (*across[:3], middle.dot(_world_normal(rig, across)))
        A.move_anchor(p["uid"], other, mirrored(rig, p["pos"][name], plane), mirrored=False)
        return
    inv = rig.matrix_world.inverted()
    left, right = inv @ p["pos0"][name], inv @ p["pos0"][other]
    # a spine on a model beside the armature's middle keeps its own middle
    middle = (left.x + right.x) / 2
    centre = middle if abs(middle) > 0.05 * abs(left.x - right.x) else 0.0
    A.move_anchor(p["uid"], other, reflect(rig, p["pos"][name], centre), mirrored=False)


def _length(points):
    return sum((b - a).length for a, b in zip(points, points[1:]))


def _is_trunk(variant, defn):
    return limb.finder_spec(variant, (defn.get("finders") or {}).get(variant))["kind"] == "trunk"


def centre_of(rig, model):
    """the local X of the middle of a flat character (its torso, else all its pieces)"""
    from . import flat_chain
    F = model["F"]
    comp = [i for i in (model.get("comp") or ()) if i in F.by_id]
    torso = flat_chain.torso_of(F, comp) if comp else None
    group = [torso] if torso is not None else [F.by_id[i] for i in comp]
    if not group:
        return 0.0
    pts = [F.world(F.shape(q)["centre"], q.depth) for q in group]
    mid = sum(pts, Vector()) / len(pts)
    return (rig.matrix_world.inverted() @ mid).x


def is_middle(rig, p, centre):
    pts = [p["pos"][n] for n in p["joint_names"]]
    x = [abs((rig.matrix_world.inverted() @ q).x - centre) for q in pts]
    return max(x) <= MIDDLE_SHARE * max(_length(pts), 1e-6)


def defn_for(context, variant):
    """the definition of a variant: an armature asset of this file, a shipped part, or a file of the user's library
    folder"""
    def holds(d):
        return variant in drop.variant_ids(d)
    for o in bpy.data.objects:
        if o.type == 'ARMATURE' and o.library is None and o.asset_data is not None and C.has(o):
            d = drop.definition_from_object(o, "local")
            if holds(d):
                return d
    from . import shelf
    from . import asset_details as P
    files = [os.path.join(shelf.ADDON_DIR, "parts.blend")]
    folder = P.library_folder(context)
    if folder and os.path.isdir(folder):
        files += [os.path.join(folder, f) for f in sorted(os.listdir(folder)) if f.endswith(".blend")]
    for path in files:
        if not os.path.isfile(path):
            continue
        with bpy.data.libraries.load(path, link=False) as (src, _dst):
            names = list(src.objects)
        for name in names:
            try:
                d = drop.read_definition_from_file(path, name)
            except Exception:          # any other object of the user's file: not an armature asset
                continue
            if holds(d):
                return d
    return None


def _other_side(side):
    return {"L": "R", "R": "L"}.get(side, side)


# places along a limb a reading is tried at: (from joint, to joint, share)
SAMPLES = ((1, 2, 0.5), (0, 1, 0.6), (0, 1, 0.9), (1, 2, 0.15))
# a reading is the other limb when its joints lie within this share of the limb's length of the mirrored ones
SAME_LIMB = 0.3
# ... and within this share they are the same but for what the reading of a hand that holds something is off
ALIKE = 0.05


def _read_at(context, defn, variant, goal, direction, allowed, aim=None):
    """the drop's own reading of the limb around the joints `goal`, looking along `direction` -> (how far its joints lie
    from them, state), the closest of a few tries, or None"""
    from . import flat
    dg = context.evaluated_depsgraph_get()
    best = None
    # first where the drop itself looked, mirrored: on a model alike on both sides that reads the same limb
    places = [aim] if aim is not None else []
    places += [goal[a].lerp(goal[b], t) for a, b, t in SAMPLES if b < len(goal)]
    for at in places:
        flat.clear()          # a flat limb is read anew, not with the pieces the last reading took
        st = drop.make_state(dg, context.scene, defn, variant, at - direction * 10.0, direction, sockets=[],
                             allowed=allowed)
        if st.get("flat") is not None and (st["tube"]["joints"][-1][1] - goal[0]).length < (
                st["tube"]["joints"][0][1] - goal[0]).length:
            # a flat limb is read from the body outward: one whose root the artist put at the other end was not found
            st = drop.make_state(dg, context.scene, defn, variant, at - direction * 10.0, direction, sockets=[],
                                 allowed=allowed, flip=True)
        if st.get("kind") != "ok" or not (st.get("tube") or {}).get("joints"):
            continue
        got = [Vector(j[1]) for j in st["tube"]["joints"]]
        if len(got) != len(goal):
            continue
        far = max((x - y).length for x, y in zip(got, goal))
        if far <= SAME_LIMB * _length(goal) and (best is None or far < best[0]):
            best = (far, st)
            if far <= 0.05 * _length(goal):
                break
    return best


def _fitted(context, rig, p, defn, middle, one_body=False):
    """the other side's limb read from the mesh: first where the model's own middle puts it, then at the plain mirror
    -> state or None. `one_body`: the middle is that of one body in the mesh, and at the plain mirror lies something
    else (another body's limb, the air beside a prop)"""
    inv = rig.matrix_world.inverted().to_3x3()
    if p.get("model") is not None or p.get("flat_plane") is not None:          # a flat limb is looked at face on
        n = Vector(p["model"]["F"].n) if p.get("model") is not None else Vector(p.get("flat_plane") or (0.0, -1.0, 0.0))
        direction, allowed = -n.normalized(), set()
    else:
        ray = (p.get("state") or {}).get("ray")
        local = inv @ (Vector(ray[1]) if ray else rig.matrix_world.to_3x3() @ Vector((0.0, 1.0, 0.0)))
        local.x = -local.x
        direction = (rig.matrix_world.to_3x3() @ local).normalized()
        allowed = {o.name for o in _meshes_of(p)}
        if not allowed:
            return None
    ray = (p.get("state") or {}).get("ray")
    for centre in (middle,) if one_body else (middle, 0.0) if middle else (0.0,):
        goal = [reflect(rig, p["pos"][n], centre) for n in p["joint_names"]]
        # a point of the mirrored ray; _read_at looks from far before it along `direction`
        aim = reflect(rig, ray[0], centre) if ray else None
        found = _read_at(context, defn, p["variant"], goal, direction, allowed, aim)
        if found is not None:
            return _alike_if_held(found, p, goal)
    return None


def _mesh_state(rig, p, centre):
    """a drop state for the mirrored limb of a 3D character: the joints reflected, the same target"""
    pts = [reflect(rig, p["pos"][n], centre) for n in p["joint_names"]]
    radius = p.get("radius", 0.03)
    src = p.get("state")
    if src is not None:
        names = [n for n in (src.get("targets") or []) if n in bpy.data.objects]
    else:
        names = [p["mesh"]] if p.get("mesh") in bpy.data.objects else []
    targets = [bpy.data.objects[n] for n in names]
    g = dict(kind="mirror", points=pts, radii=[radius] * len(pts),
             joints=[(n, q, 0.0) for n, q in zip(p["joint_names"], pts)], hinted=True, root_end="mirrored")
    t = drop.tube_from_guess(g, p["variant"], targets)
    t["joints"] = [(n, Vector(q), a) for n, q, a in zip(p["joint_names"], pts, t["arc"])]
    if src is not None and src["tube"].get("obj") is not None:
        t["obj"] = src["tube"]["obj"]
    kind = (src.get("guess") or {}).get("kind", "mesh") if src else "mesh"
    guess = dict(kind=kind, text=iface_("mirrored from %s") % p["label"], confidence=0.8, notes={}, confident=True)
    return dict(kind="ok", tube=t, sockets=[], socket_index=None, reason="", variant=p["variant"],
                ray=(Vector(pts[0]), Vector((0, 0, -1))), target=names[0] if names else None, targets=names,
                attach=None, guess=guess)


def _meshes_of(p):
    src = p.get("state")
    names = (src.get("targets") or []) if src is not None else [p.get("mesh")]
    return [bpy.data.objects[n] for n in names if n and n in bpy.data.objects]


# --------------------------------------------------------------------------------- the middle of one body in a mesh
# The bounding box of a mesh object is not the body's where the object holds more than the body: a prop in one hand, a
# second character. body_middle then tells the middle of the body the limb lies in; where the box is right it says
# nothing, so that a symmetric model is mirrored about the box as ever.
SAMPLES_ON_SURFACE = 40000          # points spread over the surface by area, whatever the mesh density
CELLS = 128          # cells along the body's largest size in the symmetry search
# a plane other than the middle of the box counts when this much more of the body and of the limb has a counterpart
# across it
CLEARLY_BETTER = 0.1
# object's session_uid -> dict(key, mesh: the evaluated arrays it was made from, surface, worked: what was worked out
# from the surface)
_surfaces = {}


def _surface(o):
    """the evaluated mesh `o` in world space -> ((vertices, island of each vertex, surface samples, island of each
    sample) or None where there are no faces, dict for what is worked out from them). Kept while the dependency graph
    reports no change, and after one while the evaluated mesh and the object's place are still what they were: a bone
    moved in Edit Mode leaves a mesh bound to it as it is. It evaluates the scene: never to be called while drawing"""
    from . import flat
    watched = flat._on_update in bpy.app.handlers.depsgraph_update_post
    dg = bpy.context.evaluated_depsgraph_get()          # pending updates are reported now, ahead of the key
    key = (flat._count["update"], len(o.data.vertices), tuple(x for row in o.matrix_world for x in row),
           tuple(x for c in o.bound_box for x in c))
    kept = _surfaces.get(o.session_uid)
    if watched and kept is not None and kept["key"] == key:
        return kept["surface"], kept["worked"]
    ev = o.evaluated_get(dg)
    try:
        me = ev.to_mesh()
    except RuntimeError:          # a hidden mesh is not evaluated
        return None, {}
    try:
        # what tells a changed mesh, in arrays that are quick to read: the places, the normals (they follow any change
        # of how the vertices are connected) and the sizes. The connections themselves take ten times as long
        co = np.empty(len(me.vertices) * 3, np.float32)
        if len(co):
            me.attributes["position"].data.foreach_get("vector", co)
        normals = np.empty_like(co)
        me.vertex_normals.foreach_get("vector", normals)
        mesh = (np.array(o.matrix_world), co, normals, np.array((len(me.edges), len(me.loops), len(me.polygons))))
        if kept is not None and all(np.array_equal(a, b) for a, b in zip(kept["mesh"], mesh)):
            kept["key"] = key
            return kept["surface"], kept["worked"]
        cache = drop._caches.get(o.name)
        if (cache is not None and cache.obj == o and cache.is_proxy
                and getattr(cache, "signature", None) == drop.signature_of_points(o, co)):
            points, tri = cache.co, cache.tri          # a dense mesh: its proxy is there already
        else:
            me.calc_loop_triangles()
            tri = np.empty(len(me.loop_triangles) * 3, np.int32)
            me.loop_triangles.foreach_get("vertices", tri)
            points, tri = co.reshape(-1, 3).astype(np.float64), tri.reshape(-1, 3)
    finally:
        ev.to_mesh_clear()
    if len(_surfaces) >= 4:
        _surfaces.clear()
    _surfaces[o.session_uid] = kept = dict(key=key, mesh=mesh, surface=_surface_of(o, points, tri), worked={})
    return kept["surface"], kept["worked"]


def _surface_of(o, co, tri):
    """the surface of _surface from the triangles `tri` of the points `co`, in the object's space"""
    if not len(tri):
        return None
    M = np.array(o.matrix_world)
    co = co @ M[:3, :3].T + M[:3, 3]
    # islands: every vertex takes the lowest number it is connected to
    label = np.arange(len(co))
    a, b = np.concatenate([tri[:, 0], tri[:, 0]]), np.concatenate([tri[:, 1], tri[:, 2]])
    while True:
        la, lb = label[a], label[b]
        if np.array_equal(la, lb):
            break
        np.minimum.at(label, np.maximum(la, lb), np.minimum(la, lb))
        while not np.array_equal(label, label[label]):
            label = label[label]
    used = np.zeros(len(co), bool)
    used[tri] = True
    _ids, island = np.unique(np.where(used, label, label[tri[0, 0]]), return_inverse=True)
    p0, p1, p2 = co[tri[:, 0]], co[tri[:, 1]], co[tri[:, 2]]
    area = np.cumsum(np.linalg.norm(np.cross(p1 - p0, p2 - p0), axis=1))
    if not area[-1] > 0.0:
        return None
    rng = np.random.default_rng(0)          # the same mesh always gives the same middle
    pick = np.minimum(np.searchsorted(area, rng.random(SAMPLES_ON_SURFACE) * area[-1]), len(tri) - 1)
    u, v = rng.random(SAMPLES_ON_SURFACE), rng.random(SAMPLES_ON_SURFACE)
    over = u + v > 1.0
    u[over], v[over] = 1.0 - u[over], 1.0 - v[over]
    samples = p0[pick] + (p1 - p0)[pick] * u[:, None] + (p2 - p0)[pick] * v[:, None]
    return co, island, samples, island[tri[pick, 0]]


def _cells(points, lo, h, n):
    """how far the points fill each cell of size `h`, 0 to 1; along X a point is shared by the two cells it lies
    between"""
    grid = np.zeros(n)
    at = (points - lo) / h
    x, y, z = at.astype(int).T
    share = at[:, 0] - x
    np.add.at(grid, (x, y, z), 1.0 - share)
    np.add.at(grid, (np.minimum(x + 1, n[0] - 1), y, z), share)
    return np.minimum(grid, 1.0, out=grid)


def _limb_symmetry(grid, points, lo, hi):
    """for every plane of _symmetry: the share of the limb (its surface `points`) that has a counterpart in the rest of
    the body's cells `grid`. The limb itself does not count: every limb is alike on both sides of its own middle"""
    limb_ = _cells(points, lo, max(float((hi - lo).max()), 1e-9) / CELLS, grid.shape)
    rest = np.maximum(grid - limb_, 0.0)
    out = np.zeros(2 * len(grid) - 1)
    for i in np.nonzero(limb_.any(axis=(1, 2)))[0]:
        y, z = np.nonzero(limb_[i])
        out[i:i + len(grid)] += rest[:, y, z] @ limb_[i, y, z]
    return out / max(float((limb_ * limb_).sum()), 1e-9)


def _symmetry(points, lo, hi):
    """for every plane x = c through the box lo..hi: the share of the cells the surface fills that have a filled
    counterpart across it -> (the planes, the shares, the filled cells)"""
    h = max(float((hi - lo).max()), 1e-9) / CELLS
    n = np.floor((hi - lo) / h).astype(int) + 2
    grid = _cells(points, lo, h, n)
    size = 2 * int(n[0])
    f = np.fft.rfft(grid, n=size, axis=0)
    both = np.fft.irfft((f * f).sum(axis=(1, 2)), n=size)[:size - 1]
    return lo[0] + np.arange(size - 1) * h / 2, both / max(float((grid * grid).sum()), 1e-9), grid


def _body_of(island, lows, highs, length, own_width):
    """the islands (indices) that make up the body around `island`"""
    size = float((highs[island] - lows[island]).max())
    if size >= 1.5 * length and highs[island][0] - lows[island][0] >= 2 * own_width:
        # a body: with it what lies within it (eyes, clothes); a prop that sticks out or a second body does not
        grow = 0.05 * size
        return np.nonzero(np.all((lows >= lows[island] - grow) & (highs <= highs[island] + grow), axis=1))[0]
    # the limb itself (a body of pieces): all the pieces that hang together
    gap = 0.01 * float((highs.max(axis=0) - lows.min(axis=0)).max())
    held = np.zeros(len(lows), bool)
    held[island] = True
    while True:
        lo, hi = lows[held].min(axis=0) - gap, highs[held].max(axis=0) + gap
        more = np.all((lows <= hi) & (highs >= lo), axis=1)
        if not (more & ~held).any():
            return np.nonzero(held)[0]
        held |= more


def body_middle(rig, frame, meshes, pts):
    """(x, width) in the space of the matrix `frame`: the middle and width of the body of a mesh object the limb along
    the world points `pts` belongs to, None where that is the middle of the object's box (or there is nothing to tell
    by). Evidence for the middle: the spine that waits or is built in that body, else the body's symmetry"""
    if len(meshes) != 1 or meshes[0].type != 'MESH' or len(pts) < 2:
        return None
    surface, worked = _surface(meshes[0])
    if surface is None:
        return None
    # the same question about the same surface has the same answer: a repeated one costs a look-up
    space = tuple(x for row in frame for x in row)
    asked = (space, tuple(tuple(p) for p in pts))
    answers = worked.setdefault("answers", {})
    found = answers.get(asked)
    if found is None:
        if len(answers) >= 256:
            answers.clear()
        found = answers[asked] = _read_body(surface, worked, space, np.array(frame.inverted()), pts)
    lopsided, middle, width, lo, hi, whole_lo, whole_hi = found
    if lopsided or abs(middle - (whole_lo + whole_hi) / 2) > 0.02 * (whole_hi - whole_lo):
        # the spine is read at every call: its handles move without the mesh changing
        inv = np.array(frame.inverted())
        for s in A.parts() if rig == A.rig_of() else ():
            if not _is_trunk(s["variant"], s.get("defn") or {}):
                continue
            spine = np.array([tuple(s["pos"][n]) for n in s["joint_names"]]) @ inv[:3, :3].T + inv[:3, 3]
            if np.all((spine.mean(axis=0) >= lo) & (spine.mean(axis=0) <= hi)):
                return float(spine[:, 0].mean()), float(width)
        return float(middle), float(width)
    return None


def _read_body(surface, worked, space, inv, pts):
    """body_middle's reading of the surface in the space `inv` takes the world to -> (something welded on, middle,
    width, the body's box low and high, the whole mesh's lowest and highest X)"""
    if space not in worked:          # the vertices, the samples and the islands' boxes in the asked space
        if len(worked) > 12:          # some MB each: an armature moved again and again asks in ever new spaces
            for k in [k for k in worked if k != "answers"]:
                del worked[k]
        co, island, samples, of = surface
        co = co @ inv[:3, :3].T + inv[:3, 3]
        count = int(island.max()) + 1
        lows, highs = np.full((count, 3), np.inf), np.full((count, 3), -np.inf)
        np.minimum.at(lows, island, co)
        np.maximum.at(highs, island, co)
        worked[space] = (samples @ inv[:3, :3].T + inv[:3, 3], of, lows, highs, float(co[:, 0].min()),
                         float(co[:, 0].max()))
    samples, of, lows, highs, whole_lo, whole_hi = worked[space]
    q = np.array([tuple(p) for p in pts]) @ inv[:3, :3].T + inv[:3, 3]
    length = float(np.linalg.norm(np.diff(q, axis=0), axis=1).sum())
    far = np.full(len(samples), np.inf)
    for a, b in zip(q, q[1:]):
        ab = b - a
        t = np.clip((samples - a) @ ab / max(float(ab @ ab), 1e-12), 0.0, 1.0)
        far = np.minimum(far, np.linalg.norm(samples - a - t[:, None] * ab, axis=1))
    near = of[far <= 0.15 * length]
    under = int(np.bincount(near).argmax()) if len(near) else int(of[far.argmin()])
    body = _body_of(under, lows, highs, length, float(np.ptp(q[:, 0])))
    if (far[np.isin(of, body)] <= 0.2 * length).mean() > 0.9:
        # the pieces that hang together are the limb and no more (a jointed figure with gaps): all pieces count
        body = np.arange(len(lows))
    lo, hi = lows[body].min(axis=0), highs[body].max(axis=0)
    width, middle = hi[0] - lo[0], (lo[0] + hi[0]) / 2
    which = (space, body.tobytes())
    if which not in worked:
        worked[which] = _symmetry(samples[np.isin(of, body)], lo, hi)
    planes, shares, grid = worked[which]
    # the limb that is mirrored has its counterpart across the body's middle: with that a cape or a shield,
    # alike on both sides of its own middle, does not outweigh the body
    both = shares + _limb_symmetry(grid, samples[(far <= 0.15 * length) & np.isin(of, body)], lo, hi)
    # the body's middle is not farther from the limb's root than the limb is long: a prop's own middle is
    ok = np.nonzero(np.abs(planes - q[0][0]) <= length)[0]
    lopsided = False
    if len(ok):
        k = int(ok[both[ok].argmax()])
        # the body's own peak there, so that every limb of it gets the same plane
        k = max(range(max(k - 3, 0), min(k + 4, len(planes))), key=lambda i: shares[i])
        best = planes[k]
        if 0 < k < len(planes) - 1:
            l_, m_, r_ = shares[k - 1], shares[k], shares[k + 1]
            # at the end of the stretch looked at `k` need not be a peak: the parabola's top could lie anywhere
            if l_ <= m_ >= r_ and l_ - 2 * m_ + r_ < 0:
                best += 0.5 * (l_ - r_) / (l_ - 2 * m_ + r_) * (planes[1] - planes[0])
        lopsided = (abs(best - middle) > 0.02 * width
                    and both[k] >= np.interp(middle, planes, both) + CLEARLY_BETTER)
        if lopsided:          # something welded on: a prop in the hand
            middle = best
    return lopsided, middle, width, lo, hi, whole_lo, whole_hi


def model_middle(rig, meshes, pts):
    """the armature-local X of the middle of the model (the bounding box of `meshes`, or of the one body in them the
    limb belongs to) when it stands beside the armature's X = 0, else 0.0. An object that is the limb itself (a robot's
    leg) says nothing about the model's middle"""
    # across a turned model the armature's X is not the body's: its own frame is looked at (_object_mirror)
    body = body_middle(rig, rig.matrix_world, meshes, pts) if model_across(rig, meshes) is None else None
    return _middle_of(rig, meshes, pts, body)


def _middle_of(rig, meshes, pts, body):
    """model_middle with the answer of body_middle given; None: by the objects' boxes alone, which reads only"""
    inv = rig.matrix_world.inverted()
    x = [(inv @ o.matrix_world @ Vector(c)).x for o in meshes for c in o.bound_box]
    own = [(inv @ q).x for q in pts]
    if not x:
        return 0.0
    width, off = max(x) - min(x), (min(x) + max(x)) / 2
    if body is not None:
        off, width = body
    if width < 2 * (max(own) - min(own)) or abs(sum(own) / len(own) - off) <= 0.03 * width:
        return 0.0
    return off if abs(off) > 0.02 * _length(pts) else 0.0


def _on_mesh(context, p, pts, others=None):
    """True when the limb along the joints `pts` lies in the mesh `p` is on as the limb of `p` itself does (or `p` is on
    none): the middle of each of its first two segments is inside, or about as far from the surface as on `p`. `others`:
    the meshes to look for `pts` in, where they are not the ones of `p` (another piece of a figure). Compared
    with `p` because clothes over the skin, holes and flipped faces leave no sure inside. Asked so that no asset is left
    in the air where the model has nothing on the other side"""
    meshes = _meshes_of(p)
    if not meshes:
        return True
    dg = context.evaluated_depsgraph_get()

    def far(points, meshes):
        """how far the middle of the first two segments lies from the surface; 0 for one well inside, and where there
        is no mesh to ask"""
        out = []
        for a, b in zip(points[:3], points[1:3]):
            middle, found = (a + b) / 2, []
            for o in meshes:
                try:
                    ok, at, normal, _face = o.closest_point_on_mesh(o.matrix_world.inverted() @ middle, depsgraph=dg)
                except RuntimeError:          # a hidden mesh is not evaluated
                    return [0.0, 0.0]
                if ok:
                    way = middle - o.matrix_world @ at
                    outward = (o.matrix_world.to_3x3().inverted().transposed() @ normal).normalized()
                    found.append(0.0 if way.dot(outward) < -0.7 * way.length else way.length)
            out.append(min(found, default=0.0))
        return out

    own = [p["pos"][n] for n in p["joint_names"]]
    near = max(0.6 * p.get("radius", 0.03), 0.05 * _length(pts))
    found = zip(far(pts, meshes if others is None else others), far(own, meshes))
    return all(there <= max(near, 1.25 * here) for there, here in found)


def _is_turned(rig, meshes):
    """True when the object of the model is turned against the armature, so that the armature's X is not the model's"""
    if not meshes:
        return False
    turn = rig.matrix_world.to_quaternion().inverted() @ meshes[0].matrix_world.to_quaternion()
    return turn.angle > math.radians(1.0)


def _object_mirror(rig, meshes, pts):
    """the mirror of a model in its object's own frame, about the middle of its bounding box (of the body the limb
    along `pts` belongs to): a function of a point"""
    frame = meshes[0].matrix_world.copy()
    inv = frame.inverted()
    x = [(inv @ o.matrix_world @ Vector(c)).x for o in meshes for c in o.bound_box]
    centre = (min(x) + max(x)) / 2
    body = body_middle(rig, frame, meshes, pts)
    if body is not None:
        centre = body[0]

    def across(point):
        local = inv @ Vector(point)
        local.x = 2.0 * centre - local.x
        return frame @ local

    return across


def _turned(context, rig, p, defn, middle):
    """the other side's limb of a model whose object is turned against the armature: mirrored in the object's own frame,
    about the middle of its bounding box, and read from the mesh there -> state or None. None as well where that mirror
    is the armature's own (an object turned about its X)"""
    meshes = _meshes_of(p)
    if not _is_turned(rig, meshes):
        return None
    across = _object_mirror(rig, meshes, [p["pos"][n] for n in p["joint_names"]])
    goal = [across(p["pos"][n]) for n in p["joint_names"]]
    own = [p["pos"][n] for n in p["joint_names"]]
    if max((a - reflect(rig, b, middle)).length for a, b in zip(goal, own)) <= 0.03 * _length(own):
        return None
    ray = (p.get("state") or {}).get("ray")
    turn = meshes[0].matrix_world.to_3x3()
    up = rig.matrix_world.to_3x3() @ Vector((0.0, 0.0, 1.0))
    if ray:
        look = Vector(ray[1])
    elif (turn @ Vector((0.0, 0.0, 1.0))).normalized().dot(up.normalized()) > 0.7:
        # a built asset keeps no ray: from the front of the model, along its arms nothing could be read
        look = turn @ Vector((0.0, 1.0, 0.0))
    else:
        look = rig.matrix_world.to_3x3() @ Vector((0.0, 1.0, 0.0))
    local = turn.inverted() @ look
    local.x = -local.x
    direction = (turn @ local).normalized()
    aim = across(ray[0]) if ray else None
    found = _read_at(context, defn, p["variant"], goal, direction, {o.name for o in meshes}, aim)
    return _alike_if_held(found, p, goal) if found is not None else None


def _alike_if_held(found, p, goal):
    """the reading `found` of the other side (_read_at) -> its state, with the joints at the mirrored ones `goal` of `p`
    when a hand of either side holds something welded into it: where such a hand ends is inferred, not measured, and the
    two sides would differ by the guess. An arm in another pose, or read clearly otherwise, keeps its own joints"""
    far, state = found
    t = state["tube"]
    if far <= ALIKE * _length(goal) and (t.get("prop") or ((p.get("state") or {}).get("tube") or {}).get("prop")):
        t["joints"] = [(j[0], q, j[2]) for j, q in zip(t["joints"], goal)]
    return state


def _is_that_limb(meshes, own, there):
    """True when the mirrored limb `there` is the limb `own` itself: the objects hold that one limb (a figure
    of separate objects), and the middle of a limb's box is no plane between two sides"""
    inv = meshes[0].matrix_world.inverted()
    x = [(inv @ o.matrix_world @ Vector(c)).x for o in meshes for c in o.bound_box]
    limb_x = [(inv @ q).x for q in own]
    if max(x) - min(x) < 2 * (max(limb_x) - min(limb_x)):          # as model_middle asks it
        return True

    def far(q):
        return min((q - a.lerp(b, min(max((q - a).dot(b - a) / max((b - a).length_squared, 1e-12), 0.0), 1.0))).length
                   for a, b in zip(own, own[1:]))

    return all(far(q) <= 2 * MIDDLE_SHARE * _length(own) for q in there)


def _turned_plain(context, rig, p, pts, middle):
    """the plain mirror of a limb of a turned model of which no other side was read: in the object's own frame where
    that agrees with the armature's mirror (a small turn) or only it lies in the mesh, else `pts`"""
    own = [p["pos"][n] for n in p["joint_names"]]
    across = _object_mirror(rig, _meshes_of(p), own)
    there = [across(q) for q in own]
    if _is_that_limb(_meshes_of(p), own, there):
        return pts
    if max((a - reflect(rig, b, middle)).length for a, b in zip(there, own)) <= 0.03 * _length(own):
        return there
    return there if not _on_mesh(context, p, pts) and _on_mesh(context, p, there) else pts


# ------------------------------------------------------------------------------------- a figure of separate objects
def _points_of(o):
    """points spread evenly over the surface of `o` in world space, from the mesh as stored: cheap, and nothing is
    evaluated. By area and not by vertices: the detailed head and shoes of a character would outweigh the rest of it"""
    from . import flat
    key = (flat._count["update"], len(o.data.vertices))
    kept = _piece_points.get(o.session_uid)
    if kept is None or kept[0] != key or flat._on_update not in bpy.app.handlers.depsgraph_update_post:
        if len(_piece_points) > 256:
            _piece_points.clear()
        kept = _piece_points[o.session_uid] = (key, _spread(o.data))
    M = np.array(o.matrix_world)
    return kept[1] @ M[:3, :3].T + M[:3, 3]


def _spread(me, count=1500):
    """`count` points spread by area over the faces of the mesh `me`; its vertices where it has no faces"""
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3).astype(np.float64)
    if not len(me.polygons):
        return co[::max(len(co) // count, 1)]
    start, total = np.empty(len(me.polygons), np.int32), np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_start", start)
    me.polygons.foreach_get("loop_total", total)
    corner = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", corner)
    rng = np.random.default_rng(0)          # the same mesh always gives the same answer
    if len(start) > 4 * count:          # a dense mesh: some of its faces tell enough
        some = rng.integers(0, len(start), 4 * count)
        start, total = start[some], total[some]
    # every face as a fan of triangles
    fan = total - 2
    first = np.repeat(start, fan)
    step = np.arange(len(first)) - np.repeat(np.cumsum(fan) - fan, fan)
    p0, p1, p2 = co[corner[first]], co[corner[first + step + 1]], co[corner[first + step + 2]]
    area = np.cumsum(np.linalg.norm(np.cross(p1 - p0, p2 - p0), axis=1))
    if not area[-1] > 0.0:
        return co[::max(len(co) // count, 1)]
    pick = np.minimum(np.searchsorted(area, rng.random(count) * area[-1]), len(area) - 1)
    u, v = rng.random((count, 1)), rng.random((count, 1))
    over = u + v > 1.0
    u[over], v[over] = 1.0 - u[over], 1.0 - v[over]
    return p0[pick] + (p1 - p0)[pick] * u + (p2 - p0)[pick] * v


def _far_from(V, pts):
    """how far each of the points `V` lies from the limb through `pts`"""
    q = np.array([tuple(p) for p in pts])
    far = np.full(len(V), np.inf)
    for a, b in zip(q, q[1:]):
        t = np.clip((V - a) @ (b - a) / max(float((b - a) @ (b - a)), 1e-12), 0.0, 1.0)
        far = np.minimum(far, np.linalg.norm(V - a - t[:, None] * (b - a), axis=1))
    return far


def _share_along(objs, pts):
    """the share of the surface of `objs` that lies along the limb through `pts`"""
    V = np.concatenate([_points_of(o) for o in objs])
    return float((_far_from(V, pts) <= PIECE_REACH * _length(pts)).mean()) if len(V) else 0.0


def _is_piece(objs, pts):
    """True when the objects of a drop hold the limb through `pts` and no more"""
    # each of them, not their sum: boots over the skin would outweigh the character that wears them
    along = all(_share_along([o], pts) >= PIECE_SHARE for o in objs)
    if len(objs) != 1 or len(objs[0].data.vertices) < 3:
        return along
    V = _points_of(objs[0])
    if not along:
        size = np.linalg.svd(V - V.mean(axis=0), compute_uv=False)
        longest = max(float(np.ptp(V[:, k])) for k in range(3))
        if size[1] > PIECE_THIN * size[0] or longest > PIECE_LONGEST * _length(pts):
            return False
    # beside the limb a character in one mesh has its other limbs: much of its surface there is farther away than the
    # limb is thick. Without this a slim one with its arms down is taken for one limb
    a, way = np.array(tuple(pts[0])), np.array(tuple(pts[-1] - pts[0]))
    t = (V - a) @ way / max(float(way @ way), 1e-12)
    far = _far_from(V[(t > 0.0) & (t < 1.0)], pts)
    if not len(far):
        return along
    skin, most = np.percentile(far, (20, 70))
    return bool(most <= max(2.5 * skin, 0.12 * _length(pts)))


def _own_of(objs, pts):
    """the objects among those of a drop that are the limb through `pts`: a limb touching the trunk is read from the
    whole group. Where another of them reaches to the elbow or knee (the skin under a sleeve) the limb is not made of
    objects of its own, and all stay"""
    if len(objs) < 2 or len(pts) < 3:
        return objs
    own = [o for o in objs if _share_along([o], pts) >= PIECE_SHARE]
    if own and len(own) < len(objs):
        V = np.concatenate([_points_of(o) for o in objs if o not in own])
        near = 0.15 * _length(pts)
        if not len(V) or all(np.linalg.norm(V - np.array(tuple(q)), axis=1).min() > near for q in pts[1:-1]):
            return own
    return objs


def _holds_both(context, rig, own, pts):
    """True when the one object in `own` holds a limb on either side of its own middle, two loose parts of its mesh:
    a pair of arms without a body, modelled in one object"""
    surface = _surface(own[0])[0]
    if surface is None:
        return False
    if model_across(rig, own) is not None:
        across = _object_mirror(rig, own, pts)
        there = [across(q) for q in pts]
    else:
        centre = model_middle(rig, own, pts)
        there = [reflect(rig, q, centre) for q in pts]
    _co, _island, samples, of = surface
    # another loose part: of one arm alone at times only a piece is read, and the mirror of that lies on the same arm
    if of[_far_from(samples, pts).argmin()] == of[_far_from(samples, there).argmin()]:
        return False
    limb_ = dict(state=dict(targets=[o.name for o in own]), pos=dict(enumerate(pts)), joint_names=range(len(pts)))
    return not _is_that_limb(own, pts, there) and _on_mesh(context, limb_, there)


def _relatives(context, own, wide=False):
    """the visible mesh objects that may belong to the figure the objects `own` are pieces of: the selected ones when
    several are selected; else those under the same parent, else (or `wide`) those in the same collections or on the
    same armature modifier. A second character or a floor may be among them: _figure looks for the
    trunk at the limb's root only"""
    picked = [o for o in context.selected_objects if o.type == 'MESH']
    if len(picked) > 1 and own[0] in picked and not wide:
        return picked
    first = own[0]
    seen = [o for o in context.view_layer.objects if o.type == 'MESH' and o.visible_get()]
    top = first
    # not up to an armature: Build parents a rigid piece to its bone, and the pieces still to be rigged are not under it
    while top.parent is not None and top.parent.type != 'ARMATURE':
        top = top.parent
    found = []
    if top != first and not wide:
        family = set(top.children_recursive) | {top}
        found = [o for o in seen if o in family]
    if len(found) <= len(own):          # nothing but the limb under its parent
        # one set, not one after the other: after a Build the limbs have the armature modifier and the trunk has not
        rigs = {m.object for m in first.modifiers if m.type == 'ARMATURE' and m.object is not None}
        colls = set(first.users_collection)
        found = [o for o in seen if not colls.isdisjoint(o.users_collection)
                 or any(m.type == 'ARMATURE' and m.object in rigs for m in o.modifiers)]
    return found


def _gathered(context, own, wide):
    """_relatives of `own` -> (their names, the low corners of their boxes, the high corners) without `own` itself. Kept
    while nothing changes: it walks every object of the scene, too much to do at each mouse move. Names, and the boxes
    in arrays, because looking up thousands of objects by name at each mouse move is too much as well"""
    from . import flat
    key = (flat._count["update"], context.view_layer.as_pointer(), wide, tuple(o.session_uid for o in own))
    kept = _family.get(wide)
    if kept is None or kept[0] != key or flat._on_update not in bpy.app.handlers.depsgraph_update_post:
        found = [o for o in _relatives(context, own, wide) if o not in own]
        box = np.array([[tuple(o.matrix_world @ Vector(c)) for c in o.bound_box] for o in found]).reshape(-1, 8, 3)
        kept = _family[wide] = (key, ([o.name for o in found], box.min(axis=1), box.max(axis=1)))
    return kept[1]


def _figure(context, rig, meshes, pts):
    """None where the objects `meshes` hold more than the limb through `pts` (a character in one mesh: its own reading
    stands). Else they are pieces of a figure, and its middle plane is -> dict(across(point): the mirrored point,
    normal: the plane's normal in armature space where the figure is turned, else None, middle: the armature X of the
    plane, pieces: the names of the figure's meshes, known: False where it does not tell which side the limb is on: no
    trunk, so the armature's X = 0 is taken, or no limb across the plane to confirm it).

    The middle, in order of trust: a spine that waits or is built near the limb; the trunk, which is the largest other
    object at the limb's root; of several the first whose mirrored side has something where the limb would be. The
    trunk's own turn may be the figure's, or say nothing (a barrel turned about itself): then the armature's X is
    tried"""
    own = _own_of([o for o in meshes if o.type == 'MESH'], pts)
    if not own or len(pts) < 2 or not _is_piece(own, pts):
        return None
    pts = [Vector(q) for q in pts]
    length = _length(pts)
    spines = [s for s in (A.parts() if rig == A.rig_of() else ())
              if _is_trunk(s["variant"], s.get("defn") or {})
              and min((s["pos"][n] - pts[0]).length for n in s["joint_names"]) <= length]
    # the root first; near a wall, or on an arm alone at its torso, the limb may have been read from its other end
    ends = [np.array(tuple(pts[i])) for i in (0, -1)]
    for wide in (False, True):          # under the limb's own parent there may be no more than the limb
        names, lo, hi = _gathered(context, own, wide)
        size = hi - lo
        # no floor or backdrop
        fits = (size.max(axis=1) <= PIECE_LONGEST * length) & (size.min(axis=1) > PIECE_FLAT * size.max(axis=1))
        gap = np.array([np.linalg.norm(np.maximum(np.maximum(lo - e, e - hi), 0.0), axis=1) for e in ends])
        trunks = []
        for i in np.nonzero(fits & (gap.min(axis=0) <= TRUNK_REACH * length))[0]:
            o = bpy.data.objects.get(names[i])
            # not the next segment of the same limb (a hand, a forearm)
            if o is not None and _share_along([o], pts) < PIECE_SHARE:
                trunks.append((bool(gap[0][i] <= TRUNK_REACH * length), float(size[i].prod()), o.name, o))
        # a hand at the limb's other end is no reason to stop looking for the trunk
        if spines or any(t[0] for t in trunks):
            break
    if not trunks and not spines and len(own) == 1 and _holds_both(context, rig, own, pts):
        return None          # both arms in one object and no body there: its own box tells the middle
    if len(own) < sum(o.type == 'MESH' for o in meshes) and not trunks:
        return None          # read from a group, and nothing tells how the figure is turned better than the group
    pieces = {o.name for o in own} | {names[i] for i in np.nonzero(fits)[0]}

    def plane(trunk, straight=False):
        normal = model_across(rig, [trunk]) if trunk is not None and not straight else None
        frame = trunk.matrix_world.copy() if normal is not None else rig.matrix_world.copy()
        inv = frame.inverted()
        if spines:
            x = [(inv @ q).x for q in (spines[0]["pos"][n] for n in spines[0]["joint_names"])]
            centre = sum(x) / len(x)
        elif trunk is not None:
            x = [(inv @ trunk.matrix_world @ Vector(c)).x for c in trunk.bound_box]
            centre = (min(x) + max(x)) / 2
        else:
            centre = 0.0

        def across(point):
            local = inv @ Vector(point)
            local.x = 2.0 * centre - local.x
            return frame @ local

        middle = centre if normal is None and abs(centre) > 0.02 * length else 0.0
        return dict(across=across, normal=normal, middle=middle, pieces=pieces, known=trunk is not None or bool(spines))

    trunks = [t[-1] for t in sorted(trunks, key=lambda t: t[:3], reverse=True)[:4]]
    planes = [(plane(o), o) for o in trunks] or [(plane(None), None)]
    planes += [(plane(o, True), o) for found, o in planes if found["normal"] is not None]
    limb_ = dict(state=dict(targets=[o.name for o in own]), pos=dict(enumerate(pts)), joint_names=range(len(pts)))
    # first the trunk itself does not confirm its plane: across a wrong one the limb often lies inside the trunk
    for strict in (True, False):
        for found, trunk in planes:
            there = [found["across"](q) for q in pts]
            # only the pieces about there: asking every mesh costs milliseconds at each mouse move
            q = np.array([tuple(v) for v in there])[:, None]
            about = fits & np.all((lo - length / 2 <= q) & (q <= hi + length / 2), axis=2).any(axis=0)
            near = [o for o in (bpy.data.objects.get(names[i]) for i in np.nonzero(about)[0]) if o is not None
                    and not (strict and o in (trunk, *trunks[:1]))]
            if near and _on_mesh(context, limb_, there, near):
                return found
    # nothing confirms the turn of the trunk
    found = planes[0][0]
    found["known"] = found["known"] and found["normal"] is None
    return found


def _figure_partner(context, p, defn, figure):
    """the other side's limb of a figure of separate objects, read from its pieces as a drop there would be -> state or
    None. No plain mirror stands in: where nothing is read the kit cannot tell, and a twin is not guessed"""
    across = figure["across"]
    own = [p["pos"][n] for n in p["joint_names"]]
    goal = [across(q) for q in own]
    ray = (p.get("state") or {}).get("ray")
    look = Vector(ray[1]) if ray else Vector((0.0, 1.0, 0.0))
    direction = (across(own[0] + look) - across(own[0])).normalized()
    found = _read_at(context, defn, p["variant"], goal, direction, figure["pieces"],
                     across(ray[0]) if ray else None)
    return found[1] if found is not None and not _same_limb(found[1], p) else None


def preview_points(context, rig, meshes, pts, radius):
    """where the drop preview shows the other side of the limb `pts`"""
    figure = _figure(context, rig, meshes, pts)
    if figure is not None:
        return [figure["across"](q) for q in pts]
    if model_across(rig, meshes) is not None:
        across = _object_mirror(rig, meshes, pts)
        there = [across(q) for q in pts]
        limb_ = dict(state=dict(targets=[o.name for o in meshes]), pos=dict(enumerate(pts)),
                     joint_names=range(len(pts)), radius=radius)
        if not _is_that_limb(meshes, pts, there) and _on_mesh(context, limb_, there):
            return there
    centre = model_middle(rig, meshes, pts)
    return [reflect(rig, q, centre) for q in pts]


def preview_prepare(context, rig, state):
    """preview_points for a drop state, worked out where the drop searches: it reads the mesh, which a draw
    callback must not do -> (state, the points) for preview_drawn, or None"""
    tube_ = state.get("tube") or {}
    if (rig is None or rig.type != 'ARMATURE' or not rig.data.use_mirror_x or state.get("kind") != "ok"
            or state.get("flat") is not None or not tube_.get("joints")):
        return None
    meshes = [bpy.data.objects[n] for n in state.get("targets") or () if n in bpy.data.objects]
    pts = [Vector(j[1]) for j in tube_["joints"]]
    return state, preview_points(context, rig, meshes, pts, tube_.get("r0", 0.03))


def preview_drawn(rig, state, prepared, pts):
    """the other side of the limb `pts` as the draw callback shows it: what preview_prepare found for this state, until
    then the mirror about the middle of the objects' boxes. Reads only"""
    if prepared is not None and prepared[0] is state:
        return prepared[1]
    meshes = [bpy.data.objects[n] for n in state.get("targets") or () if n in bpy.data.objects]
    centre = _middle_of(rig, meshes, pts, None)
    return [reflect(rig, q, centre) for q in pts]


def _same_limb(state, p):
    """True when what was read is the limb of `p` itself: two legs stand close enough for that"""
    got = [Vector(j[1]) for j in state["tube"]["joints"]]
    own = [p["pos"][n] for n in p["joint_names"]]
    there = sum((a - b).length for a, b in zip(got, own))
    return there < 0.05 * _length(own) * len(own)


def _figure_side(p, figure):
    """L or R of a new limb on a figure of pieces, told by the figure's middle: the drop could only look at the limb's
    own object"""
    if p["kind"] != "new" or p.get("side") not in ("L", "R") or not figure["known"]:
        return
    root = p["pos"][p["joint_names"][0]]
    way = root - figure["across"](root)
    normal = Vector(figure["normal"]) if figure["normal"] is not None else Vector((1.0, 0.0, 0.0))
    side = "L" if way.dot(A.rig_of().matrix_world.to_3x3() @ normal) > 0.0 else "R"
    if side != p["side"]:
        p["side"], p["side_set"], p["label"] = side, True, A.part_label(p["variant"], side)
        A.unique_label(p)


def partner_for(context, rig, p, free_only=False):
    """the unbuilt asset for the other side of `p` (a new drop, or a built asset for Mirror to Other Side)
    -> (part or None, words why none). An asset that is there already becomes the twin of `p` instead: no part comes
    back then, and twin_of(p) tells. free_only: one that is another limb's twin is left to it"""
    if rig is None:
        return None, rpt_("no armature to mirror in")
    defn = p.get("defn") or defn_for(context, p["variant"])
    if defn is None:
        return None, rpt_("the asset %s is made from is not to be found: not mirrored") % p["label"]
    if _is_trunk(p["variant"], defn):
        return None, ""
    flat_part = p.get("model") is not None or p.get("flat_plane") is not None
    own = [p["pos"][n] for n in p["joint_names"]]
    # a limb that is an object of its own: the figure's middle comes from the other pieces (flat ones: flat*.py)
    figure = None if flat_part else _figure(context, rig, _meshes_of(p), own)
    if figure is not None:
        if figure["known"]:
            p.pop("across", None)          # the drop took the turn of the limb's object for the figure's
        if figure["normal"] is not None:
            p["across"] = figure["normal"]
        _figure_side(p, figure)
    elif not flat_part:
        # a new pair finds its plane anew; a built asset that has none yet gets the model's normal
        normal = (p.get("across") or model_across(rig, _meshes_of(p)) or ())[:3]
        if normal:
            p["across"] = tuple(normal)
    if figure is not None:
        middle = figure["middle"]
    elif p.get("model") is not None:
        middle = centre_of(rig, p["model"])
        middle = middle if abs(middle) > 0.02 * _length(own) else 0.0
    else:
        middle = model_middle(rig, _meshes_of(p), own)
    if figure is not None:
        on_middle = max((figure["across"](q) - q).length for q in own) <= 2 * MIDDLE_SHARE * _length(own)
    else:
        on_middle = not flat_part and is_middle(rig, p, middle)
    if on_middle:
        return None, rpt_("%s is on the model's middle: it has no other side") % p["label"]
    # where the object's box is not the middle of the body the limb is on, the armature's X = 0 says nothing either
    one_body = (figure is None and not flat_part and model_across(rig, _meshes_of(p)) is None
                and body_middle(rig, rig.matrix_world, _meshes_of(p), own) is not None)
    pts = [reflect(rig, q, middle if one_body else 0.0) for q in own]
    there = [pts[0], reflect(rig, own[0], middle)]
    if figure is not None:
        there = [figure["across"](own[0])]
    elif not flat_part and _is_turned(rig, _meshes_of(p)):
        there.append(_object_mirror(rig, _meshes_of(p), own)(own[0]))
    taken = None
    for o in A.parts():          # an asset that is there already on the other side is not doubled
        if (o is not p and o["variant"] == p["variant"] and o["side"] == _other_side(p["side"])
                and min((o["pos"][o["joint_names"][0]] - t).length for t in there)
                <= 0.2 * max(_length(pts), 1e-6)):
            # pairing it would break the pair it is in; a free one further on may still be taken
            if free_only and twin_of(o) is not None and twin_of(o) is not p:
                taken = o
                continue
            o["twin"], p["twin"] = p["uid"], o["uid"]
            _frame(rig, p, o)
            # placed one by one on a model that is turned or beside the armature's middle: the mirror of this pair is
            # not the armature's X = 0 that follow() reflects about, so both keep how far they are from that one and a
            # drag moves the twin as the model's own mirror does
            if p.get("across") or middle:
                _apart(rig, p, o)
            else:          # what a former pair left, made before the armature was put under the model, is not theirs
                for a in (p, o):
                    a.pop("apart", None)
            return None, rpt_("%s is there already on the other side") % o["label"]
    if taken is not None:          # still no second asset in that place
        return None, rpt_("%s is there already on the other side") % taken["label"]
    # beside the middle the plain mirror misses the limb, so it is read from the mesh there; a flat limb needs its
    # pieces read in any case
    # on a model turned against the armature the mirrored limb is where the object's own mirror puts it
    state = None if flat_part or figure is not None else _turned(context, rig, p, defn, middle)
    turned = state is not None and not _same_limb(state, p)
    if figure is not None:
        state = _figure_partner(context, p, defn, figure)
        turned = state is not None and figure["normal"] is not None
        if state is None:
            note = rpt_("%s not mirrored: no limb found on the other side") % p["label"]
            p["mirror_note"] = note
            return None, note
        if figure["normal"] is None:
            p.pop("across", None)
    elif not turned:
        state = _fitted(context, rig, p, defn, middle, one_body) if middle or flat_part else None
        if state is None and not flat_part and not one_body and not _on_mesh(context, p, pts):
            # a model that is not alike on both sides, one arm lower than the other: a limb read near the mirror
            state = _fitted(context, rig, p, defn, 0.0)
        if state is not None and not flat_part and _same_limb(state, p):
            state = None
    read = state is not None
    if state is None:
        if flat_part:
            return None, rpt_("not mirrored: nothing drawn on the other side")
        state = _mesh_state(rig, p, middle if one_body else 0.0)
        if p.get("across"):
            pts = _turned_plain(context, rig, p, pts, middle)
        if not _on_mesh(context, p, pts):
            note = rpt_("%s not mirrored: no limb found on the other side") % p["label"]
            p["mirror_note"] = note
            return None, note
    q = A._new_record(context, state, defn)
    if p.get("side") in ("L", "R"):
        q["side"] = _other_side(p["side"])
        q["label"] = A.part_label(p["variant"], q["side"])
    fitted = read and (bool(middle) or not flat_part)
    if not fitted:          # the plain mirror: the joints are the reflected ones
        for n, pos in zip(q["joint_names"], pts):
            q["pos"][n] = pos.copy()
            q["pos0"][n] = pos.copy()
            if flat_part:
                # a flat limb's handles are read from its pieces again after a click; mirrored ones stay
                q["moved"].add(n)
    q["flip_bend"] = bool(p.get("flip_bend"))
    q["turned"] = bool(p.get("turned"))          # the other side of a turned limb is turned: it leaves sockets alike
    if p["kind"] == "new":
        q["skin"], q["parent"] = p.get("skin"), p.get("parent")
    else:
        q["skin"] = bool(p["options"]["skin"]) and p.get("mesh") in bpy.data.objects
        q["parent"] = bool(p["options"]["parent"]) or flat_part
        if q["skin"]:
            q["skin_info"] = dict(offered=True, default=True,
                                  warning=rpt_("the mesh is skinned to this armature already"), reasons=[])
    A.sync_part(q)
    A.unique_label(q)
    q["twin"], p["twin"] = p["uid"], q["uid"]
    _frame(rig, p, q)
    if fitted or p.get("across") or (one_body and middle):          # follow() keeps the distance from X = 0
        _apart(rig, p, q)
    if turned:
        note = rpt_("%s fitted to its own limb: the model is turned against the armature") % q["label"]
    elif middle:
        how = rpt_("fitted to its own limb") if read else rpt_("mirrored as it is, no limb read there")
        note = rpt_("%s %s: the model stands %.0f cm beside the armature's middle") % (q["label"], how,
                                                                                       abs(middle) * 100)
    elif fitted:
        note = rpt_("%s fitted to its own limb: the model is not alike on both sides") % q["label"]
    else:
        return q, rpt_("%s mirrored") % q["label"]
    p["mirror_note"] = q["mirror_note"] = note
    return q, note


def _built_meshes(rig, p):
    """the objects a built asset holds. An asset bound to several objects at once names none on its collection: they
    are told by what they follow, the asset's weights or one of its bones as their parent"""
    if p.get("mesh") in bpy.data.objects:
        return [bpy.data.objects[p["mesh"]]]
    coll = rig.data.collections_all.get(p["coll"])
    bones = {n for n in json.loads(coll.get("bfa_rigging_bones", "[]"))
             if n in rig.data.bones and rig.data.bones[n].use_deform} if coll is not None else set()
    out = []
    for o in bpy.data.objects:
        if o.type != 'MESH':
            continue
        if o.parent == rig and o.parent_type == 'BONE':
            if o.parent_bone in bones:
                out.append(o)
        elif any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers):
            own = {g.index for g in o.vertex_groups if g.name in bones}
            if own and any(g.group in own and g.weight > 0.0 for v in o.data.vertices for g in v.groups):
                out.append(o)
    return out


def pair_built(rig):
    """built assets that mirror each other (same variant, L and R, roots in mirrored places) are twins again after the
    session is read from the armature"""
    built = [p for p in A.parts() if p["kind"] == "built"]
    for p in built:
        if p.get("twin") is not None and A.part(p["twin"]) is not None:
            continue
        if p["side"] != "L":
            continue
        others = [q for q in built if q["variant"] == p["variant"] and q["side"] == "R" and q.get("twin") is None]
        if not others:          # asked at every change of the armature, and _built_meshes reads weights
            continue
        pts = [p["pos"][n] for n in p["joint_names"]]
        # a flat character's drawings are not looked for: their middle comes from the roots (below)
        meshes = _built_meshes(rig, p) if p.get("flat_plane") is None else []
        for q in others:
            # a pair fitted on a model beside the middle is a pair all the same
            centres = [0.0, model_middle(rig, meshes, pts)]
            if p.get("flat_plane") is not None:          # a flat character's middle: half way between the two roots
                inv = rig.matrix_world.inverted()
                centres.append(((inv @ pts[0]).x + (inv @ q["pos"][q["joint_names"][0]]).x) / 2)
            places = [reflect(rig, pts[0], c) for c in centres]
            if p.get("flat_plane") is None and _is_turned(rig, meshes):
                places.append(_object_mirror(rig, meshes, pts)(pts[0]))
            # a figure of pieces beside the armature's middle: its own middle, not that of the limb's object
            figure = _figure(bpy.context, rig, meshes, pts) if p.get("flat_plane") is None else None
            if figure is not None:
                places = [places[0], figure["across"](pts[0])]
                centres = [0.0, figure["middle"]]
            # the stored plane holds also after the mesh was moved
            places += [mirrored(rig, pts[0], a["across"]) for a in (p, q) if len(a.get("across") or ()) > 3]
            for place in places:
                if (place - q["pos"][q["joint_names"][0]]).length <= 0.2 * max(_length(pts), 1e-6):
                    p["twin"], q["twin"] = q["uid"], p["uid"]
                    _frame(rig, p, q)
                    # beside the plane, or on a turned model: the pair keeps the distance from the exact mirror
                    if (p.get("across") or any(abs(v) > 0.02 * _length(pts) for v in centres[1:])
                            or _is_turned(rig, meshes)):
                        _apart(rig, p, q)
                    break


# --------------------------------------------------------------------------------------------- removing a built asset
def remove_built(context, rig, coll_names):
    """_remove_built all or nothing (restore.py); with the last asset gone the armature and its meshes are as before
    the first one"""
    from . import restore
    meshes = [o for o in bpy.data.objects
              if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)]
    snap = restore.Snapshot(context, dict(attach=dict(rig=rig.name), tube=dict(objs=meshes)), {})
    try:
        with restore.holding():
            restore.absorb(rig)
            done = _remove_built(context, rig, coll_names)
            if A.asset_colls(rig):
                restore.note_left(rig)
            if done and not A.asset_colls(rig):
                edit = context.mode == 'EDIT_ARMATURE'
                others = [o.name for o in context.objects_in_mode if o != rig] if edit else []
                restore.to_baseline(context, rig)
                if edit:
                    from . import entry
                    entry.back_to_edit(context, rig, [], others=others)
    except Exception:
        snap.restore(context)
        raise
    snap.discard()
    return done


def _remove_built(context, rig, coll_names):
    """takes built assets out of the armature: their bones, collections, drivers and vertex groups; objects parented to
    those bones let go and stay where they are. Bones of other assets that hung from them hang from the next bone up.
    -> labels removed. The caller's operator makes it one undo step."""
    from . import restore
    edit = context.mode == 'EDIT_ARMATURE'
    others = [o.name for o in context.objects_in_mode if o != rig] if edit else []
    if rig.mode == 'EDIT':
        rig.update_from_editmode()
    if context.object is not None and context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    done = []
    for name in coll_names:
        coll = rig.data.collections_all.get(name)
        if coll is None:
            continue
        bones = [b for b in json.loads(coll.get("bfa_rigging_bones", "[]")) if b in rig.data.bones]
        deform = [b for b in bones if rig.data.bones[b].use_deform]
        # the collections this asset filled
        held = {c.name for b in bones for c in rig.data.bones[b].collections}
        restore.give_back(rig, coll)
        for o, _b in attach.release_children(rig, bones):
            mw = o.matrix_world.copy()
            o.parent, o.parent_type = None, 'OBJECT'
            o.matrix_world = mw
        base = json.loads(rig.data.get(restore.BASE, "{}"))
        for o in bpy.data.objects:
            if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers):
                # bones built without skin can have the names of another armature's groups here: those are its own
                theirs = {b.name for m in o.modifiers if m.type == 'ARMATURE' and m.object not in (None, rig)
                          for b in m.object.data.bones if b.use_deform} - attach.made_here(o, rig, True)
                for g in [o.vertex_groups.get(n) for n in deform if n not in theirs]:
                    if g is not None:
                        o.vertex_groups.remove(g)
                # the record of what the kit made here must not go on naming them: a group of that name made later is
                # somebody else's (attach.group_in_the_way)
                rec = base.get("meshes", {}).get(o.name, {})
                if rec.get("made"):
                    rec["made"] = [n for n in rec["made"] if n not in deform]
        if base:
            rig.data[restore.BASE] = json.dumps(base, separators=(",", ":"))
        context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode='EDIT')
        ebs = rig.data.edit_bones
        gone = set(bones)
        for eb in ebs:
            par = eb.parent
            while par is not None and par.name in gone:
                par = par.parent
            if eb.name not in gone and par is not eb.parent:
                eb.use_connect = False
                eb.parent = par
        for n in bones:
            if n in ebs:
                ebs.remove(ebs[n])
        bpy.ops.object.mode_set(mode='OBJECT')
        if rig.animation_data:
            drivers = rig.animation_data.drivers
            for fc in [f for f in drivers if any(('"%s"' % n) in f.data_path for n in bones)]:
                drivers.remove(fc)
        build_part.remove_part_collection(rig.data, coll)
        build_part.remove_emptied(rig.data, held, json.loads(rig.data.get(restore.BASE, "{}")).get("colls", ()))
        done.append(name)
    if done and not A.asset_colls(rig) and restore.BASE not in rig.data and rig.data.get("bfa_rig_prov") == "kit":
        # built by an earlier version, so there is no record to go back to: the kit's tags and the trunk's middle and
        # top that drops remember go with the last asset
        for k in ("bfa_rig_version", "bfa_rig_prov", "bfa_rig_source", "bfa_rig_body", "bfa_rigging_kit",
                  "bfa_rig_trunk_xc", "bfa_rig_trunk_zc"):
            if k in rig.data:
                del rig.data[k]
    drop.LAST_BUILT.clear()
    if edit:
        from . import entry
        context.view_layer.objects.active = rig
        entry.back_to_edit(context, rig, [], others=others)
    return done
