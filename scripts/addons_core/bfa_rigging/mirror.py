# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: the armature's own X-Axis Mirror option applied to armature assets, and removing a built asset.

The mirror plane is what Blender's X-Axis Mirror uses, the armature's own X = 0, on a 3D and on a flat character alike. Where the model stands beside that plane the mirrored
limb would miss it, so the other side's asset is read from the mesh, as a drop reads one (partner_for), and only where no limb is read it stays the plain mirror. From then on a
handle moved on one side puts its twin at the exact mirror, as the stock option does with bones; a pair fitted beside the plane keeps the distance it was fitted with (_apart).

Twins: two assets that mirror each other carry each other's uid in part["twin"]. While the option is on, a handle moved on one moves its counterpart, and Remove takes both.
"""
import json
import os

import bpy
from mathutils import Vector

from . import adjust as A
from . import attach
from . import build as build_part
from . import contract as C
from . import drop
from . import limb

MIDDLE_SHARE = 0.08          # a limb whose joints lie closer than this share of its length to the plane is on the middle and has no other side


def on():
    rig = A.rig_of()
    return rig is not None and bool(rig.data.use_mirror_x)


def twin_of(p):
    return A.part(p.get("twin")) if p is not None and p.get("twin") is not None else None


def reflect(rig, pos, centre=0.0):
    local = rig.matrix_world.inverted() @ Vector(pos)
    local.x = 2.0 * centre - local.x
    return rig.matrix_world @ local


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
    q["pos"][other] = reflect(A.rig_of(), p["pos"][name])
    if other in (p.get("apart") or {}):          # BFA #7405 (review): a fitted pair: the plain mirror took the twin's joint out of its limb at the first touch
        q["pos"][other] += p["apart"][other]
    q["moved"].add(other)
    A.sync_part(q)


def _apart(rig, p, q):
    """BFA #7405 (review): remembers on both assets of a pair that stands beside the mirror plane how far each joint is from the exact mirror of its counterpart (world space)"""
    for a, b in ((p, q), (q, p)):
        a["apart"] = {n: b["pos"][n] - reflect(rig, a["pos"][n]) for n in a["joint_names"] if n in b["pos"]}


def _socket_pair(p, name):
    """BFA #7405: the left and right socket of one asset (a spine's shoulders, its hips) are a pair too: with X-Axis Mirror the other one follows, and with it what is linked
    to it (the root of a limb dropped there)"""
    if not (name.startswith("sock_") and name[-2:] in ("_L", "_R")):
        return
    other = name[:-1] + ("R" if name[-1] == "L" else "L")
    if other not in p["pos"] or (p["uid"], other) in A.ADJ.get("selected", ()):          # both picked and moved: each goes where the drag puts it
        return
    rig = A.rig_of()
    inv = rig.matrix_world.inverted()
    left, right = inv @ p["pos0"][name], inv @ p["pos0"][other]
    middle = (left.x + right.x) / 2          # BFA #7405 (review): a spine on a model beside the armature's middle keeps its own middle
    A.move_anchor(p["uid"], other, reflect(rig, p["pos"][name], middle if abs(middle) > 0.05 * abs(left.x - right.x) else 0.0), mirrored=False)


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
    """the definition of a variant: an armature asset of this file, a shipped part, or a file of the user's library folder"""
    def holds(d):
        return variant in drop.variant_ids(d)
    for o in bpy.data.objects:
        if o.type == 'ARMATURE' and o.library is None and o.asset_data is not None and C.has(o):
            d = drop.definition_from_object(o, "local")
            if holds(d):
                return d
    from . import shelf
    from . import partedit as P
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
            except Exception:
                continue
            if holds(d):
                return d
    return None


def _other_side(side):
    return {"L": "R", "R": "L"}.get(side, side)


SAMPLES = ((1, 2, 0.5), (0, 1, 0.6), (0, 1, 0.9), (1, 2, 0.15))          # places along a limb a reading is tried at: (from joint, to joint, share)
SAME_LIMB = 0.3          # a reading is the other limb when its joints lie within this share of the limb's length of the mirrored ones


def _read_at(context, defn, variant, goal, direction, allowed, aim=None):
    """BFA #7405: the drop's own reading of the limb around the joints `goal`, looking along `direction` -> (how far its joints lie from them, state), the closest of a few tries,
    or None"""
    from . import flat
    dg = context.evaluated_depsgraph_get()
    best = None
    places = [aim] if aim is not None else []          # first where the drop itself looked, mirrored: on a model alike on both sides that reads the same limb
    places += [goal[a].lerp(goal[b], t) for a, b, t in SAMPLES if b < len(goal)]
    for at in places:
        flat.clear()          # BFA #7394 - a flat limb is read anew, not with the pieces the last reading took
        st = drop.make_state(dg, context.scene, defn, variant, at - direction * 10.0, direction, sockets=[], allowed=allowed)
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


def _fitted(context, rig, p, defn, middle):
    """the other side's limb read from the mesh: first where the model's own middle puts it, then at the plain mirror -> state or None"""
    inv = rig.matrix_world.inverted().to_3x3()
    if p.get("model") is not None or p.get("flat_plane") is not None:          # BFA #7394 - a flat limb is looked at face on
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
    for centre in (middle, 0.0) if middle else (0.0,):
        goal = [reflect(rig, p["pos"][n], centre) for n in p["joint_names"]]
        aim = reflect(rig, ray[0], centre) if ray else None          # a point of the mirrored ray; _read_at looks from far before it along `direction`
        found = _read_at(context, defn, p["variant"], goal, direction, allowed, aim)
        if found is not None:
            return found[1]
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
    g = dict(kind="mirror", points=pts, radii=[radius] * len(pts), joints=[(n, q, 0.0) for n, q in zip(p["joint_names"], pts)], hinted=True, root_end="mirrored")
    t = drop.tube_from_guess(g, p["variant"], targets)
    t["joints"] = [(n, Vector(q), a) for n, q, a in zip(p["joint_names"], pts, t["arc"])]
    if src is not None and src["tube"].get("obj") is not None:
        t["obj"] = src["tube"]["obj"]
    return dict(kind="ok", tube=t, sockets=[], socket_index=None, reason="", variant=p["variant"], ray=(Vector(pts[0]), Vector((0, 0, -1))),
                target=names[0] if names else None, targets=names, attach=None, guess=dict(kind=(src.get("guess") or {}).get("kind", "mesh") if src else "mesh", text="mirrored from %s" % p["label"],
                                                                                          confidence=0.8, notes={}, confident=True))


def _meshes_of(p):
    src = p.get("state")
    names = (src.get("targets") or []) if src is not None else [p.get("mesh")]
    return [bpy.data.objects[n] for n in names if n and n in bpy.data.objects]


def model_middle(rig, meshes, pts):
    """BFA #7405: the armature-local X of the middle of the model (the bounding box of `meshes`) when it stands beside the armature's X = 0, else 0.0. An object that is the limb
    itself (a robot's leg) says nothing about the model's middle"""
    inv = rig.matrix_world.inverted()
    x = [(inv @ o.matrix_world @ Vector(c)).x for o in meshes for c in o.bound_box]
    own = [(inv @ q).x for q in pts]
    if not x:
        return 0.0
    width, off = max(x) - min(x), (min(x) + max(x)) / 2
    if width < 2 * (max(own) - min(own)) or abs(sum(own) / len(own) - off) <= 0.03 * width:
        return 0.0
    return off if abs(off) > 0.02 * _length(pts) else 0.0


def _on_mesh(p, pts):
    """True when the mirrored joints lie on the mesh the limb is on (by its bounding box), or when it is on none"""
    meshes = _meshes_of(p)
    if not meshes:
        return True
    pad = 0.1 * _length(pts)
    corners = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    lo = [min(c[i] for c in corners) - pad for i in range(3)]
    hi = [max(c[i] for c in corners) + pad for i in range(3)]
    mid = pts[len(pts) // 2]
    return all(lo[i] <= mid[i] <= hi[i] for i in range(3))


def partner_for(context, rig, p):
    """the unbuilt asset for the other side of `p` (a new drop, or a built asset for Mirror to Other Side) -> (part or None, words why none)"""
    if rig is None:
        return None, "no armature to mirror in"
    defn = p.get("defn") or defn_for(context, p["variant"])
    if defn is None:
        return None, "the asset %s is made from is not to be found: not mirrored" % p["label"]
    if _is_trunk(p["variant"], defn):
        return None, ""
    flat_part = p.get("model") is not None or p.get("flat_plane") is not None
    own = [p["pos"][n] for n in p["joint_names"]]
    if p.get("model") is not None:
        middle = centre_of(rig, p["model"])
        middle = middle if abs(middle) > 0.02 * _length(own) else 0.0
    else:
        middle = model_middle(rig, _meshes_of(p), own)
    if not flat_part and is_middle(rig, p, middle):
        return None, "%s is on the model's middle: it has no other side" % p["label"]
    pts = [reflect(rig, q) for q in own]
    there = [pts[0], reflect(rig, own[0], middle)]
    for o in A.parts():          # an asset that is there already on the other side is not doubled
        if o is not p and o["variant"] == p["variant"] and o["side"] == _other_side(p["side"]) and min((o["pos"][o["joint_names"][0]] - t).length for t in there) <= 0.2 * max(_length(pts), 1e-6):
            o["twin"], p["twin"] = p["uid"], o["uid"]
            return None, "%s is there already on the other side" % o["label"]
    # BFA #7405: beside the middle the plain mirror misses the limb, so it is read from the mesh there; a flat limb needs its pieces read in any case
    state = _fitted(context, rig, p, defn, middle) if middle or flat_part else None
    read = state is not None
    if state is None:
        if flat_part:
            return None, "not mirrored: nothing drawn on the other side"
        state = _mesh_state(rig, p, 0.0)
    q = A._new_record(context, state, defn)
    if p.get("side") in ("L", "R"):
        q["side"] = _other_side(p["side"])
        q["label"] = A.part_label(p["variant"], q["side"])
    if not (read and middle):          # the plain mirror: the joints are the reflected ones
        for n, pos in zip(q["joint_names"], pts):
            q["pos"][n] = pos.copy()
            q["pos0"][n] = pos.copy()
            if flat_part:
                q["moved"].add(n)          # BFA #7394 - a flat limb's handles are read from its pieces again after a click; mirrored ones stay
    q["flip_bend"] = bool(p.get("flip_bend"))
    if p["kind"] == "new":
        q["skin"], q["parent"] = p.get("skin"), p.get("parent")
    else:
        q["skin"] = bool(p["options"]["skin"]) and p.get("mesh") in bpy.data.objects
        q["parent"] = bool(p["options"]["parent"]) or flat_part
        if q["skin"]:
            q["skin_info"] = dict(offered=True, default=True, warning="the mesh is skinned to this armature already", reasons=[])
    A.sync_part(q)
    A.unique_label(q)
    q["twin"], p["twin"] = p["uid"], q["uid"]
    if read and middle:
        _apart(rig, p, q)
    if middle:
        how = "fitted to its own limb" if read else "mirrored as it is, no limb read there"
        note = "%s %s: the model stands %.0f cm beside the armature's middle" % (q["label"], how, abs(middle) * 100)
    elif not flat_part and not _on_mesh(p, pts):
        note = "%s mirrored as it is: there is no mesh across the armature's middle" % q["label"]
    else:
        return q, "%s mirrored" % q["label"]
    p["mirror_note"] = q["mirror_note"] = note
    return q, note


def pair_built(rig):
    """built assets that mirror each other (same variant, L and R, roots in mirrored places) are twins again after the session is read from the armature"""
    built = [p for p in A.parts() if p["kind"] == "built"]
    for p in built:
        if p.get("twin") is not None and A.part(p["twin"]) is not None:
            continue
        if p["side"] != "L":
            continue
        pts = [p["pos"][n] for n in p["joint_names"]]
        meshes = [bpy.data.objects[p["mesh"]]] if p.get("mesh") in bpy.data.objects else []
        for q in built:
            if q["variant"] != p["variant"] or q["side"] != "R" or q.get("twin") is not None:
                continue
            centres = [0.0, model_middle(rig, meshes, pts)]          # a pair fitted on a model beside the middle is a pair all the same
            if p.get("flat_plane") is not None:          # a flat character's middle: half way between the two roots
                inv = rig.matrix_world.inverted()
                centres.append(((inv @ pts[0]).x + (inv @ q["pos"][q["joint_names"][0]]).x) / 2)
            for c in centres:
                if (reflect(rig, pts[0], c) - q["pos"][q["joint_names"][0]]).length <= 0.2 * max(_length(pts), 1e-6):
                    p["twin"], q["twin"] = q["uid"], p["uid"]
                    if any(abs(v) > 0.02 * _length(pts) for v in centres[1:]):          # BFA #7405 (review): beside the plane
                        _apart(rig, p, q)
                    break


# --------------------------------------------------------------------------------------------- removing a built asset
def remove_built(context, rig, coll_names):
    """_remove_built all or nothing (restore.py); with the last asset gone the armature and its meshes are as before the first one"""
    from . import restore
    meshes = [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)]
    snap = restore.Snapshot(context, dict(attach=dict(rig=rig.name), tube=dict(objs=meshes)), {})
    try:
        with restore.holding():
            restore.absorb(rig)          # BFA #7405 (review)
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
    """takes built assets out of the armature: their bones, collections, drivers and vertex groups; objects parented to those bones let go and stay where they are.
    Bones of other assets that hung from them hang from the next bone up. -> labels removed. The caller's operator makes it one undo step."""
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
        held = {c.name for b in bones for c in rig.data.bones[b].collections}          # BFA #7405: the collections this asset filled
        restore.give_back(rig, coll)          # BFA #7405 (review)
        for o, _b in attach.release_children(rig, bones):
            mw = o.matrix_world.copy()
            o.parent, o.parent_type = None, 'OBJECT'
            o.matrix_world = mw
        for o in bpy.data.objects:
            if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers):
                for g in [o.vertex_groups.get(n) for n in deform]:
                    if g is not None:
                        o.vertex_groups.remove(g)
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
            for fc in [f for f in rig.animation_data.drivers if any(('"%s"' % n) in f.data_path for n in bones)]:
                rig.animation_data.drivers.remove(fc)
        build_part.remove_part_collection(rig.data, coll)
        build_part.remove_emptied(rig.data, held, json.loads(rig.data.get(restore.BASE, "{}")).get("colls", ()))
        done.append(name)
    if done and not A.asset_colls(rig) and restore.BASE not in rig.data and rig.data.get("bfa_rig_prov") == "kit":          # BFA #7405: built by an earlier version, so there is no
        for k in ("bfa_rig_version", "bfa_rig_prov", "bfa_rig_source", "bfa_rig_body", "bfa_rigging_kit"):              # record to go back to: the kit's tags go with the last asset
            if k in rig.data:
                del rig.data[k]
    drop.LAST_BUILT.clear()
    drop.BUILT_EARLIER[:] = []
    if edit:
        from . import entry
        context.view_layer.objects.active = rig
        entry.back_to_edit(context, rig, [], others=others)
    return done
