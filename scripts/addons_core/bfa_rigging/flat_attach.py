# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7394 - flat rigs: attaching the pieces to the built bones, and taking that back.

A piece that belongs to one segment is parented to that segment's bone. A piece that spans several segments (a limb drawn as one piece) and a loose part of a mesh are
weighted: vertex groups of their own vertices and an Armature modifier.

Invariants:
  * attaching never moves anything at rest: the world matrix is kept by the parent inverse alone, so location, rotation and scale of a piece are never written;
  * only pieces of the limb are touched; a vertex outside the limb gets no weight (nothing else can be pulled along);
  * every change is recorded, and restore() puts back the same parent, parent bone, parent inverse, mesh data and groups;
  * an existing parent is only replaced when the artist said so (questions() lists them first).
"""
import numpy as np
import bpy
from mathutils import Matrix, Vector

from . import flat

MODIFIER = "Rig kit (flat)"


def pieces_of(model):
    """[(Piece, [segments])] of the limb"""
    F = model["F"]
    out = []
    for pid in model["chosen"]:
        segs = [k for k, ids in enumerate(model["slots"]) if pid in ids]
        if pid in F.by_id and segs:
            out.append((F.by_id[pid], segs))
    return out


def weighted(piece, segs):
    return piece.part is not None or len(segs) > 1


def holding(ob):
    """BFA #7394 - the Child Of constraints that carry an object: a second parent. Kept next to a bone parent they would count twice (the piece jumps when the target has moved)"""
    return [c for c in ob.constraints if c.type == 'CHILD_OF' and c.target is not None and not c.mute and c.influence > 0.0]


def unusable(model):
    """BFA #7394 - why the limb's pieces cannot be attached (said at the drop, not as an error at Build), or None"""
    dg = bpy.context.evaluated_depsgraph_get()
    for piece, _segs in pieces_of(model):
        ob = bpy.data.objects.get(piece.obj)
        if ob is None:
            continue
        if ob.library is not None and ob.override_library is None:
            return "%s is linked from another file: make a library override first" % ob.name
        if piece.part is not None and len(ob.evaluated_get(dg).data.vertices) != len(ob.data.vertices):
            return "a modifier adds geometry to %s: apply it first" % ob.name
    return None


def questions(model, rig_name=None):
    """[(object, its parent)] of the pieces whose parent would be replaced"""
    out = []
    for piece, segs in pieces_of(model):
        ob = bpy.data.objects.get(piece.obj)
        if ob is not None and not weighted(piece, segs) and ob.parent is None and holding(ob):
            out.append((ob.name, holding(ob)[0].target.name))
        if ob is not None and not weighted(piece, segs) and ob.parent is not None and ob.parent.name != rig_name:
            out.append((ob.name, ob.parent.name))
    return out


def segment_bones(rig, deform_names, joints):
    """one deform bone per segment of the placed chain: the one whose head is at the segment's start (the longer one when two start there: not the twist half)"""
    out = []
    MW = rig.matrix_world
    for a, b in zip(joints, joints[1:]):
        def cost(n):
            bone = rig.data.bones[n]
            h, t = MW @ bone.head_local, MW @ bone.tail_local
            return (h - a).length + abs((t - a).normalized().dot((b - a).normalized()) - 1.0) - 0.01 * (t - h).length
        out.append(min(deform_names, key=cost))
    return out


def parent_keep(obj, rig, bone, mw):
    obj.parent = rig
    obj.parent_type = 'BONE'
    obj.parent_bone = bone
    pb = rig.pose.bones[bone]
    base = rig.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.length, 0))          # bone parenting hangs at the tail
    obj.matrix_parent_inverse = base.inverted() @ mw @ obj.matrix_basis.inverted()


def chain_weights(P, joints, band):
    """weights of points (N,3) over the segments of a joint chain: 1 on the own segment, blended linearly across `band[k]` metres at joint k"""
    J = [np.array(j) for j in joints]
    arcs = [0.0]
    for a, b in zip(J, J[1:]):
        arcs.append(arcs[-1] + float(np.linalg.norm(b - a)))
    best = np.full(len(P), np.inf)
    s = np.zeros(len(P))
    for k, (a, b) in enumerate(zip(J, J[1:])):
        d = b - a
        L = max(float(np.linalg.norm(d)), 1e-9)
        t = (P - a) @ d / (L * L)
        tc = np.clip(t, 0 if k else -1.0, 1 if k < len(J) - 2 else 2.0)
        dist = np.linalg.norm(P - a - tc[:, None] * d, axis=1)
        sel = dist < best
        best[sel] = dist[sel]
        s[sel] = arcs[k] + tc[sel] * L
    n = len(J) - 1
    W = np.zeros((len(P), n))
    W[:, 0] = 1.0
    for k in range(1, n):
        f = np.clip((s - arcs[k] + band[k - 1]) / max(2 * band[k - 1], 1e-9), 0, 1)
        moved = W[:, :k].sum(axis=1) * f
        W[:, :k] *= (1 - f)[:, None]
        W[:, k] += moved
    return W


def part_vertices(me, part):
    """vertex indices of one loose part (None: all), numbered as flat.flat_parts numbers the parts"""
    n = len(me.vertices)
    if part is None:
        return np.arange(n)
    me.calc_loop_triangles()
    tri = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", tri)
    tri = tri.reshape(-1, 3)
    lab = flat.loose_labels(n, tri)
    roots = np.unique(lab[tri[:, 0]])
    return np.nonzero(lab == roots[part])[0]


def _cut(ob, parts, length):
    """a drawing on a few vertices cannot bend: cut its edges until they are short (UVs follow). parts: loose part numbers to cut."""
    import bmesh
    me = ob.data
    wanted = set()
    for p in parts:
        wanted.update(int(i) for i in part_vertices(me, p))
    if len(wanted) >= 100:
        return
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    mine = [bm.verts[i] for i in wanted]
    faces = {f for v in mine for f in v.link_faces}
    if len(wanted) == 4 and len(faces) == 1:          # a picture plane: an even grid
        bmesh.ops.subdivide_edges(bm, edges=list(next(iter(faces)).edges), cuts=40, use_grid_fill=True)
    else:
        M = ob.matrix_world
        target = length / 40.0
        for _ in range(7):
            edges = {e for f in faces if f.is_valid for e in f.edges}
            long_ = [e for e in edges if (M @ e.verts[0].co - M @ e.verts[1].co).length > target]
            if not long_ or len(bm.verts) > 20000:
                break
            res = bmesh.ops.subdivide_edges(bm, edges=long_, cuts=1)
            tri = bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if f.is_valid and len(f.verts) > 3 and (f in faces or any(v in f.verts for v in mine))])
            faces = {f for v in bm.verts if v.is_valid for f in v.link_faces if f in faces or f in tri["faces"]} | set(tri["faces"])
    bm.to_mesh(me)
    bm.free()
    me.update()


def attach(context, rig, deform_names, joints, model, replace=True):
    """joints: world Vectors of the built chain, root to tip. -> dict(pieces={id: (how, bones)}, kept=[ids], undo=[records])"""
    deform = [n for n in deform_names if n in rig.data.bones]
    bones = segment_bones(rig, deform, joints)
    context.view_layer.update()
    seg = [(joints[i + 1] - joints[i]).length for i in range(len(joints) - 1)]
    band = [0.18 * min(seg[k], seg[k + 1]) for k in range(len(seg) - 1)]
    rep = dict(pieces={}, kept=[], undo=[])
    by_obj = {}
    for piece, segs in pieces_of(model):
        by_obj.setdefault(piece.obj, []).append((piece, segs))
    for name, items in by_obj.items():
        ob = bpy.data.objects.get(name)
        if ob is None:
            continue
        rec = dict(name=name, parent=ob.parent.name if ob.parent else None, type=ob.parent_type, bone=ob.parent_bone, verts=list(ob.parent_vertices),
                   inverse=ob.matrix_parent_inverse.copy(), data=None, groups=[], modifier=None, was_parented=False, muted=[], fake=False)
        piece, segs = items[0]
        if not weighted(piece, segs):
            if ((ob.parent is not None and ob.parent != rig) or holding(ob)) and not replace:
                rep["kept"].append(piece.id)
                continue
            mw = ob.matrix_world.copy()
            for c in holding(ob):
                c.mute = True
                rec["muted"].append(c.name)
            parent_keep(ob, rig, bones[segs[0]], mw)
            rec["was_parented"] = True
            rep["pieces"][piece.id] = ("bone parent", [bones[segs[0]]])
        else:
            bend = [p.part for p, s in items if len(s) > 1]
            if bend and (ob.data.users > 1 or len(part_vertices(ob.data, bend[0])) < 100):
                rec["fake"] = ob.data.use_fake_user
                rec["data"] = ob.data.name          # the drawing is cut on a copy: the original data is kept (shared data stays untouched too)
                ob.data.use_fake_user = True
                ob.data = ob.data.copy()
                ob.data.use_fake_user = False
                _cut(ob, bend, sum(seg))
            me = ob.data
            M = np.array(ob.matrix_world)
            for piece, segs in items:
                vi = part_vertices(me, piece.part)
                if len(segs) > 1:
                    co = np.array([tuple(me.vertices[int(i)].co) for i in vi])
                    W = chain_weights(co @ M[:3, :3].T + M[:3, 3], joints, band)
                    # only the segments this drawing covers
                    keep = np.zeros(W.shape[1])
                    keep[segs] = 1.0
                    W = W * keep
                    W /= np.maximum(W.sum(axis=1), 1e-9)[:, None]
                else:
                    W = np.zeros((len(vi), len(bones)))
                    W[:, segs[0]] = 1.0
                for k in segs:
                    b = bones[k]
                    g = ob.vertex_groups.get(b)
                    if g is None:
                        g = ob.vertex_groups.new(name=b)
                        rec["groups"].append(b)
                    for i in np.nonzero(W[:, k] > 1e-4)[0]:
                        g.add([int(vi[i])], float(W[i, k]), 'REPLACE')
                rep["pieces"][piece.id] = ("weights", [bones[k] for k in segs])
            md = next((m for m in ob.modifiers if m.type == 'ARMATURE' and m.object == rig and m.name.startswith(MODIFIER)), None)
            if md is None:
                md = ob.modifiers.new(MODIFIER, 'ARMATURE')
                md.object = rig
                rec["modifier"] = md.name
            me.update()
        rep["undo"].append(rec)
    context.view_layer.update()
    return rep


def restore(records):
    """put every attached piece back as it was (Remove Last Armature Asset)"""
    for rec in reversed(records):
        ob = bpy.data.objects.get(rec["name"])
        if ob is None:
            continue
        if rec["modifier"] and rec["modifier"] in ob.modifiers:
            ob.modifiers.remove(ob.modifiers[rec["modifier"]])
        for n in rec["groups"]:
            if n in ob.vertex_groups:
                ob.vertex_groups.remove(ob.vertex_groups[n])
        if rec["data"] and rec["data"] in bpy.data.meshes:
            cut = ob.data
            ob.data = bpy.data.meshes[rec["data"]]
            ob.data.use_fake_user = rec["fake"]
            if cut.users == 0:
                bpy.data.meshes.remove(cut)
        for n in rec["muted"]:
            if n in ob.constraints:
                ob.constraints[n].mute = False
        if rec["was_parented"]:
            ob.parent = bpy.data.objects.get(rec["parent"]) if rec["parent"] else None
            ob.parent_type = rec["type"]
            ob.parent_bone = rec["bone"]
            ob.parent_vertices = rec["verts"]
            ob.matrix_parent_inverse = rec["inverse"]
