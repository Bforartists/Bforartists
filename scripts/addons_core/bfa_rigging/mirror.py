# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: the armature's own X-Axis Mirror option applied to armature assets, and removing a built asset.

The mirror plane is what Blender's X-Axis Mirror uses, the armature's local X = 0. A flat character is drawn around its own middle, which need not be the armature's origin,
so there the plane goes through the middle of the character's torso (kept per part as "mirror_c", a local X).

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
        return
    other = name if name in q["pos"] else _other_name(name)
    if other not in q["pos"]:
        return
    q["pos"][other] = reflect(A.rig_of(), p["pos"][name], p.get("mirror_c", 0.0))
    q["moved"].add(other)
    A.sync_part(q)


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


def _flat_partner(context, rig, p, defn, centre):
    """the pieces of the other side of a flat character: the drop's own reading at the mirrored place of the limb -> (state or None, reason)"""
    from . import flat
    pts = [p["pos"][n] for n in p["joint_names"]]
    if p.get("model") is not None:
        n = Vector(p["model"]["F"].n)
    else:
        n = Vector(p.get("flat_plane") or (0.0, -1.0, 0.0)).normalized()
    reason = "nothing drawn on the other side"
    for a, b, t in ((1, 2, 0.5), (0, 1, 0.6), (0, 1, 0.9), (1, 2, 0.15)):
        if b >= len(pts):
            continue
        at = reflect(rig, pts[a].lerp(pts[b], t), centre)
        flat.clear()
        st = drop.make_state(context.evaluated_depsgraph_get(), context.scene, defn, p["variant"], at + n * 10.0, -n, sockets=[], allowed=set())
        if st.get("kind") == "ok" and st.get("flat") is not None:
            return st, ""
        reason = st.get("reason") or reason
    return None, reason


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


def _mesh_near(p, pts):
    """True when the mirrored joints lie on the mesh the limb is on (by its bounding box), or when it is on none"""
    src = p.get("state")
    names = (src.get("targets") or []) if src is not None else [p.get("mesh")]
    meshes = [bpy.data.objects[n] for n in names if n and n in bpy.data.objects]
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
    centre = 0.0
    if p.get("model") is not None:
        centre = centre_of(rig, p["model"])
    if not flat_part and is_middle(rig, p, centre):
        return None, "%s is on the middle: nothing to mirror" % p["label"]
    pts = [reflect(rig, p["pos"][n], centre) for n in p["joint_names"]]
    for o in A.parts():          # an asset that is there already on the other side is not doubled
        if o is not p and o["variant"] == p["variant"] and o["side"] == _other_side(p["side"]) and (o["pos"][o["joint_names"][0]] - pts[0]).length <= 0.2 * max(_length(pts), 1e-6):
            o["twin"], p["twin"] = p["uid"], o["uid"]
            o["mirror_c"] = p["mirror_c"] = centre
            return None, "%s is there already on the other side" % o["label"]
    if not flat_part and not _mesh_near(p, pts):          # BFA #7405: an armature away from the model's middle mirrors into empty space: said, not built there
        return None, "%s not mirrored: across the armature's middle there is no mesh (put the armature in the model's middle)" % p["label"]
    if flat_part:
        state, why = _flat_partner(context, rig, p, defn, centre)
        if state is None:
            return None, "not mirrored: %s" % why
        if state.get("flat") is not None and p.get("model") is None:
            centre = centre_of(rig, state["flat"])
            pts = [reflect(rig, p["pos"][n], centre) for n in p["joint_names"]]
    else:
        state = _mesh_state(rig, p, centre)
    q = A._new_record(context, state, defn)
    if p.get("side") in ("L", "R"):
        q["side"] = _other_side(p["side"])
        q["label"] = A.part_label(p["variant"], q["side"])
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
    q["twin"], p["twin"] = p["uid"], q["uid"]
    q["mirror_c"] = p["mirror_c"] = centre
    return q, "%s mirrored" % q["label"]


def pair_built(rig):
    """built assets that mirror each other (same variant, L and R, roots in mirrored places) are twins again after the session is read from the armature"""
    built = [p for p in A.parts() if p["kind"] == "built"]
    for p in built:
        if p.get("twin") is not None and A.part(p["twin"]) is not None:
            continue
        if p["side"] != "L":
            continue
        pts = [p["pos"][n] for n in p["joint_names"]]
        for q in built:
            if q["variant"] != p["variant"] or q["side"] != "R" or q.get("twin") is not None:
                continue
            centres = [0.0]
            if p.get("flat_plane") is not None:          # a flat character's middle: half way between the two roots
                inv = rig.matrix_world.inverted()
                centres = [((inv @ pts[0]).x + (inv @ q["pos"][q["joint_names"][0]]).x) / 2]
            for c in centres:
                if (reflect(rig, pts[0], c) - q["pos"][q["joint_names"][0]]).length <= 0.2 * max(_length(pts), 1e-6):
                    p["twin"], q["twin"] = q["uid"], p["uid"]
                    p["mirror_c"] = q["mirror_c"] = c
                    break


# --------------------------------------------------------------------------------------------- removing a built asset
def remove_built(context, rig, coll_names):
    """_remove_built all or nothing (restore.py); with the last asset gone the armature and its meshes are as before the first one"""
    from . import restore
    meshes = [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)]
    snap = restore.Snapshot(context, dict(attach=dict(rig=rig.name), tube=dict(objs=meshes)), {})
    try:
        with restore.holding():
            restore.absorb(rig)          # BFA #7405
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
        restore.give_back(rig, coll)          # BFA #7405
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
