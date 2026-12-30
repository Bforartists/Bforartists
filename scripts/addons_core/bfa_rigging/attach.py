# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Attaching the target objects to a built rig: which mesh may be skinned by default, bone parenting of rigid pieces,
weights for loose pieces that lie along a limb, and envelope sizes from the measured radius. Nothing here runs by
itself: the build calls it with what was chosen.

A limb found on a mesh is bound by Build, unless the mesh already follows another armature or is shared or linked data;
where no limb was found the artist decides. Only the new bones' groups are added to a mesh's weights, and pieces are
parented, never merged.

Why bone parenting for pieces: a robot arm is many rigid shells. Parented to the nearest deform bone with the world
matrix kept, a piece stays where it is and follows that bone rigidly. When a whole sub-tree of objects lies near one
bone, only its top is parented, so the sub-tree keeps its own layout.
"""
import json

import numpy as np
import bpy
from bpy.app.translations import pgettext_rpt as rpt_
from mathutils import Vector, Matrix

from . import build


# --------------------------------------------------------------------------------------------- what a target is
def open_edge_fraction(me):
    """share of the edges of an evaluated mesh that do not have exactly two faces (cheap, numpy)"""
    ne = len(me.edges)
    if ne == 0:
        return 0.0
    nl = len(me.loops)
    le = np.empty(nl, np.int32)
    me.loops.foreach_get("edge_index", le)
    cnt = np.bincount(le, minlength=ne)
    return float((cnt != 2).sum()) / ne


def bind_refusal(obj):
    """why this mesh is never written to, or None. Vertex groups live on the mesh data: data linked from a library (a
    library override's mesh) cannot keep new groups, they are gone after save and reload while the Armature modifier
    stays; data shared by several objects would change on all of them."""
    if obj.library is not None or obj.data.library is not None or obj.data.override_library is not None:
        return rpt_("the mesh data comes from a library")
    users = obj.data.users - obj.data.use_fake_user
    if users > 1:
        return rpt_("the mesh data is shared by %d objects") % users
    return None


def made_here(obj, rig, held):
    """names of the vertex groups the kit made on this mesh for this armature, by the armature's record. held: the
    armature deforms the mesh"""
    from . import restore
    made = set(json.loads(rig.data.get(restore.BASE, "{}")).get("meshes", {}).get(obj.name, {}).get("made", ()))
    # the record of a Build is written at its end: an asset bound a moment ago is known by its collection. A group of
    # meshes skinned at once names none ("")
    for coll in rig.data.collections_all:
        if coll.get("bfa_rigging_skin") and coll.get("bfa_rigging_mesh") in ((obj.name, "") if held else (obj.name,)):
            made.update(json.loads(coll.get("bfa_rigging_bones", "[]")))
    return made


def group_in_the_way(obj, rig):
    """why a bind of `rig` must not write to this mesh, or None. A bind writes into the groups named like the armature's
    deform bones. On a mesh the armature does not deform yet such a group is another armature's or the artist's, unless
    the armature's own record says the kit made it here (the artist may have taken the modifier off since). On a mesh it
    does deform, the group is in the way only if another armature deforms the mesh with a bone of that name too: two
    armatures can have bones of one name as long as only one of them was bound there. The record alone does not count
    where another armature deforms the mesh with that bone and this one does not: a duplicated armature brings the
    record of the first one along, and the groups are the first one's."""
    if rig is None:
        return None
    bones = rig.data.bones
    named = [g.name for g in obj.vertex_groups if g.name in bones and bones[g.name].use_deform]
    if not named:
        return None
    mods = {m.object for m in obj.modifiers if m.type == 'ARMATURE' and m.object is not None}
    held = rig in mods or (obj.parent == rig and obj.parent_type == 'ARMATURE')
    theirs = {b.name for o in mods if o != rig for b in o.data.bones if b.use_deform}
    if held and theirs.isdisjoint(named):          # the usual mesh, and every piece of a pile: the record is not read
        return None
    made = made_here(obj, rig, held)
    for name in named:
        if (name in theirs and name not in made) if held else (name in theirs or name not in made):
            return rpt_("the vertex group %s has the name of a bone of %s") % (name, rig.name)
    return None


def skin_info(obj, depsgraph, finder_ok=True, own=None, into=None):
    """What the skinning option says about one mesh object. -> dict(offered, default, warning, reasons): default on only
    for a simple mesh (one object, no weights, no armature modifier, a closed surface); offered but off, with a plain
    warning, when the mesh already has weights or an armature from elsewhere, or is not a closed surface (the automatic
    weights of a pile of plates are messy). into = the armature a Build would add to: not offered where a group of the
    mesh is in the way of its bones (group_in_the_way)."""
    reasons, warn = [], None
    # A rig of this kit that deforms the mesh is a second limb built into it: its modifier and its weights are the kit's
    # own and no warning. So is the armature being built into (own): a hand-made armature that skins the mesh already is
    # no foreign one. While an armature is being edited only that one counts: a character the kit rigged with ANOTHER
    # armature would get a second Armature modifier by default.
    mods = [m.object for m in obj.modifiers if m.type == 'ARMATURE' and m.object is not None]
    kit_rigs = [o for o in mods if (o == own if own is not None else "bfa_rig_version" in o.data)]
    kit_bones = set(b.name for r in kit_rigs for b in r.data.bones)
    arm_mods = [o.name for o in mods if o not in kit_rigs]
    weighted = False
    foreign = [g for g in obj.vertex_groups if g.name not in kit_bones]
    if foreign:
        idx = set(g.index for g in foreign)
        weighted = any(any(g.group in idx and g.weight > 0.0 for g in v.groups) for v in obj.data.vertices)
    if arm_mods:
        reasons.append(rpt_("an Armature modifier from %s") % ", ".join(arm_mods))
    if weighted:
        reasons.append(rpt_("vertex groups with weights"))
    ev = obj.evaluated_get(depsgraph)
    me = ev.to_mesh()
    try:
        frac = open_edge_fraction(me)
    finally:
        ev.to_mesh_clear()
    if frac > 0.005:
        reasons.append(rpt_("%.0f %% open edges (not a closed skin)") % (100 * frac))
    if not finder_ok:
        reasons.append(rpt_("the limb was not measured on this mesh"))
    # before the Build the option already says that this mesh will not be written
    refused = bind_refusal(obj) or group_in_the_way(obj, into)
    if refused:
        reasons.append(refused)
    if arm_mods or weighted:
        source = rpt_(" from %s") % ", ".join(arm_mods) if arm_mods else ""
        warn = rpt_("this mesh already has weights%s: skinning adds the new bones' groups and one more Armature "
                    "modifier; the old weights stay, and the mesh keeps its parent "
                    "(a mesh with no parent gets the new rig)") % source
    elif frac > 0.005:
        warn = rpt_("this mesh is not a closed skin: automatic weights would be messy")
    if refused:
        warn = rpt_("the mesh is not bound: %s") % refused
    # a limb measured on the mesh is bound by default (else Build looks as if it failed): open edges only warn. Off only
    # where binding would touch somebody else's work (another armature) or where no limb was measured
    off = bool(arm_mods) or bool(refused) or not finder_ok
    return dict(offered=not refused, default=not off, warning=warn, reasons=reasons, refused=refused,
                open_edges=round(frac, 4), weighted=weighted,
                foreign=bool(arm_mods or weighted), armature_modifiers=arm_mods, kit_rigs=[r.name for r in kit_rigs])


# --------------------------------------------------------------------------------------------- bones
def deform_segments(rig, names):
    """world-space (name, head, tail) of the named bones at rest"""
    Mw = rig.matrix_world
    out = []
    for n in names:
        b = rig.data.bones[n]
        out.append((n, Mw @ b.head_local, Mw @ b.tail_local))
    return out


def _seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-12)))
    return (p - (a + ab * t)).length


def nearest_bone(rig, names, point):
    segs = deform_segments(rig, names)
    return min(segs, key=lambda s: _seg_dist(point, s[1], s[2]))[0]


def piece_point(obj):
    """where a piece is: the centre of its bounding box in world space (pivots of exported scene graphs coincide, so
    they say nothing)"""
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    return sum(pts, Vector()) / 8.0


# --------------------------------------------------------------------------------------------- loose pieces of bigger
# objects
def _loose_pieces(me):
    parent = list(range(len(me.vertices)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for e in me.edges:
        a, b = find(e.vertices[0]), find(e.vertices[1])
        if a != b:
            parent[a] = b
    out = {}
    for i in range(len(parent)):
        out.setdefault(find(i), []).append(i)
    return list(out.values())


def _nearer_to_others(rig, me, comp, pts, segs, theirs):
    """the piece has weights on other bones of this armature that lie nearer to it than the new ones: it stays theirs"""
    has = {g.group for i in comp for g in me.vertices[i].groups if g.group in theirs and g.weight > 0.0}
    if not has:
        return False
    M = rig.matrix_world
    old = [(M @ theirs[k].head_local, M @ theirs[k].tail_local) for k in has]
    to_old = sum(min(_seg_dist(q, a, b) for a, b in old) for q in pts)
    return to_old < sum(min(_seg_dist(q, a, b) for _n, a, b in segs) for q in pts)


def follow_pieces(rig, deform_names, objs):
    """a character of many pieces in a few big objects: an object that is not the limb's as a whole can still hold
    pieces of it (a sleeve in the body's mesh), and those stayed behind when the limb was posed. A loose piece that lies
    along the new bones, and is no bigger than the limb, gets weights on the nearest of them and the object an Armature
    modifier. -> (pieces, objects)"""
    segs = deform_segments(rig, deform_names)
    if not segs:
        return 0, 0
    length = sum((b - a).length for _n, a, b in segs)
    pieces = touched = 0
    for o in objs:
        # nor one whose groups are not this armature's to write or to take weights out of
        if o.parent == rig and o.parent_type == 'BONE' or bind_refusal(o) or group_in_the_way(o, rig):
            continue
        # skinned to another armature: somebody else's work
        if any(m.type == 'ARMATURE' and m.object not in (None, rig) for m in o.modifiers):
            continue
        theirs = {g.index: rig.data.bones[g.name] for g in o.vertex_groups
                  if g.name in rig.data.bones and rig.data.bones[g.name].use_deform and g.name not in deform_names}
        M, me = o.matrix_world, o.data
        # a piece with weights in a group the artist locked stays as it is
        locked = {g.index for g in o.vertex_groups
                  if g.lock_weight and g.name in rig.data.bones and rig.data.bones[g.name].use_deform}
        locked_names = {o.vertex_groups[k].name for k in locked}
        P = [M @ v.co for v in me.vertices]
        mine = []
        for comp in _loose_pieces(me):
            pts = [P[i] for i in comp]
            size = max((max(q[k] for q in pts) - min(q[k] for q in pts)) for k in range(3))
            if size > length:
                continue
            if any(g.group in locked and g.weight > 0.0 for i in comp for g in me.vertices[i].groups):
                continue
            if any(min(segs, key=lambda s: _seg_dist(q, s[1], s[2]))[0] in locked_names for q in pts):
                continue
            near = sum(min(_seg_dist(q, a, b) for _n, a, b in segs) < 0.14 * length for q in pts)
            if near > 0.7 * len(pts) and not _nearer_to_others(rig, me, comp, pts, segs, theirs):
                mine.append(comp)
        if not mine:
            continue
        groups = {}
        for comp in mine:
            for k in theirs:          # one owner: a piece an earlier limb took followed both limbs by half
                if k not in locked:
                    o.vertex_groups[k].remove(comp)
            for i in comp:
                n = min(segs, key=lambda s: _seg_dist(P[i], s[1], s[2]))[0]
                groups.setdefault(n, []).append(i)
        for n, idx in groups.items():
            g = o.vertex_groups.get(n) or o.vertex_groups.new(name=n)
            g.add(idx, 1.0, 'REPLACE')
        if not any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers):
            m = o.modifiers.new("Armature", 'ARMATURE')
            m.object = rig
            build._order_modifier(o, rig)
        pieces, touched = pieces + len(mine), touched + 1
    return pieces, touched


# --------------------------------------------------------------------------------------------- rigid parenting
def plan_units(assign, taken):
    """assign: {mesh object: bone name} for the taken meshes. -> [(object, bone)] the objects to parent: the top of
    every sub-tree whose taken meshes all go to one bone; a mesh whose children go elsewhere is parented on its own (its
    children are visited separately)."""
    taken = set(taken)

    def bones_below(n, memo):
        if n in memo:
            return memo[n]
        s = set()
        if n in assign:
            s.add(assign[n])
        for c in n.children:
            s |= bones_below(c, memo)
        memo[n] = s
        return s
    memo = {}
    units = []
    roots = set()
    for m in taken:
        r = m
        # a mesh already under a rig: the rig is no piece (it was parented to itself)
        while r.parent is not None and r.parent.type != 'ARMATURE':
            r = r.parent
        roots.add(r)

    left_memo = {}

    def left_out_below(n):
        """a mesh below n that is not taken (the artist clicked it out): its sub-tree must not be parented by its top,
        or the piece follows anyway"""
        if n in left_memo:
            return left_memo[n]
        r = (n.type == 'MESH' and n not in taken) or any(left_out_below(c) for c in n.children)
        left_memo[n] = r
        return r

    def visit(n):
        bs = bones_below(n, memo)
        if not bs:
            return
        if len(bs) == 1 and not left_out_below(n):
            units.append((n, next(iter(bs))))
            return
        if n in assign:
            units.append((n, assign[n]))
        for c in n.children:
            visit(c)
    for r in sorted(roots, key=lambda o: o.name):
        visit(r)
    return units


def bone_parent_matrix(rig, bone_name):
    b = rig.data.bones[bone_name]
    return rig.matrix_world @ b.matrix_local @ Matrix.Translation((0.0, b.length, 0.0))


def parent_to_bone(obj, rig, bone_name):
    """bone parenting with the world matrix kept; -> the record that undoes it"""
    mw = obj.matrix_world.copy()
    rec = dict(obj=obj.name, parent=obj.parent.name if obj.parent else None, parent_type=obj.parent_type,
               parent_bone=obj.parent_bone, parent_inverse=[list(r) for r in obj.matrix_parent_inverse],
               basis=[list(r) for r in obj.matrix_basis], bone=bone_name)
    obj.parent = rig
    obj.parent_type = 'BONE'
    obj.parent_bone = bone_name
    obj.matrix_parent_inverse = bone_parent_matrix(rig, bone_name).inverted()
    obj.matrix_basis = mw
    return rec


def parent_objects(rig, deform_names, objs):
    """Parent `objs` (mesh objects) to the nearest of the deform bones; sub-trees under one bone are parented by their
    top. -> (records, plan)"""
    bpy.context.view_layer.update()
    assign = {o: nearest_bone(rig, deform_names, piece_point(o)) for o in objs}
    units = plan_units(assign, objs)
    recs = []
    for o, b in units:
        recs.append(parent_to_bone(o, rig, b))
    bpy.context.view_layer.update()
    return recs, dict(assigned={o.name: b for o, b in assign.items()}, units=[(o.name, b) for o, b in units])


def release_children(rig, bone_names):
    """the objects bone-parented to one of `bone_names` (used when a part is rebuilt in place and its pieces must stay
    where they are) -> [(obj, bone)]"""
    return [(o, o.parent_bone) for o in bpy.data.objects
            if o.parent == rig and o.parent_type == 'BONE' and o.parent_bone in bone_names]


def reseat_children(rig, children, world_matrices):
    """after bones moved in rest: parent again with the recorded world matrices, so a child stays where it was"""
    for o, bn in children:
        if bn in rig.data.bones:
            o.parent_bone = bn
            o.matrix_parent_inverse = bone_parent_matrix(rig, bn).inverted()
            o.matrix_basis = world_matrices[o.name]


# --------------------------------------------------------------------------------------------- envelopes
# the envelope distance is the limb radius times this: the zone a bone takes without reaching a neighbour's
ENVELOPE_FACTOR = 1.25


def set_envelopes(rig, deform_names, joint_positions, radius_of):
    """Envelope distance and head/tail radius of each built deform bone from the measured limb radius.
    `radius_of(point)` gives the radius at a world point (the centre line's radius, or the target's size along the bone
    when nothing was measured). Edit Mode on the rig for the moment."""
    ctx = bpy.context
    ctx.view_layer.objects.active = rig
    mode0 = rig.mode
    if mode0 != 'EDIT':
        bpy.ops.object.mode_set(mode='EDIT')
    scale = sum(rig.matrix_world.to_scale()) / 3.0
    out = {}
    for n in deform_names:
        e = rig.data.edit_bones.get(n)
        if e is None:
            continue
        rh = radius_of(rig.matrix_world @ e.head) / max(scale, 1e-9)
        rt = radius_of(rig.matrix_world @ e.tail) / max(scale, 1e-9)
        e.head_radius, e.tail_radius = rh, rt
        e.envelope_distance = ENVELOPE_FACTOR * max(rh, rt)
        e.envelope_weight = 1.0
        out[n] = (round(rh, 4), round(rt, 4))
    if mode0 != 'EDIT':
        bpy.ops.object.mode_set(mode=mode0 if mode0 in {'OBJECT', 'POSE'} else 'OBJECT')
    return out


def radius_function(points, radii):
    """radius at a world point: the radius of the nearest centre-line point"""
    pts = [Vector(p) for p in points]

    def f(p):
        k = min(range(len(pts)), key=lambda i: (pts[i] - p).length)
        return float(radii[min(k, len(radii) - 1)])
    return f
