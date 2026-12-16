# SPDX-License-Identifier: GPL-2.0-or-later
"""build.py - creates the armature, the vertex groups and the Armature modifier from a pipeline.Result (steps 9 and 10).

Purpose
    create_armature(context, bones, name, collection)   one armature object, ordinary connected bone chains, one bone
                                                         collection `Deform`, nothing else (no drivers, no properties).
    bind_smooth / bind_rigid / bind_automatic            weights into vertex groups named after the bones, Armature
                                                         modifier first in the stack, mesh parented to the armature.
    find_rig / remove_rig                                what object.bfa_quick_rig_remove uses.
    Connection: ops.py calls these in order; weights.py computes the numbers; pipeline.py the bones.

Invariants / limits
    * The armature object sits at the root of the first bone (its origin), identity rotation and scale; bone
      coordinates are relative to it. A mesh keeps its world matrix when it is parented (parent inverse set).
    * Vertex groups are made only for bones that carry weight on that mesh. Groups of the same name that already exist on
      the mesh make the operator refuse (ops.py), so nothing is overwritten.
    * Weights are computed on the ORIGINAL mesh vertices (not the evaluated ones): modifiers that change the vertex
      count before the Armature modifier (Subdivision, Mirror) are not accounted for; the Armature modifier is put first.
"""
import re
import numpy as np
import bpy
from mathutils import Vector

from . import weights as W

# Round 2, point 6: the rig is recognised by DATA, not by names. The armature data carries custom properties that follow the rig description
# convention (`bfa_rig_*`, _misc/anim-rig-08-rig-description.md, section 2.2): version 1, provenance `kit` (written by a tool), and the origin of the
# rig. Plain Blender keeps them and ignores them, bones can be renamed freely (Quick Bendy Bone renames, so can the animator).
RIG_VERSION = 1
PROP_VERSION = 'bfa_rig_version'
PROP_PROV = 'bfa_rig_prov'
PROP_ORIGIN = 'bfa_rig_origin'
ORIGIN = 'quick_rig'
# Rigs made by round 1 carry no property: they are still found by the old chain-prefix rule (legacy), so files made before round 2 keep working.
BENDY_SHAPE_PREFIX = 'BendyShape'   # review patch: Remove deletes only bone shape objects of this name (made by Quick Bendy Bone), never the user's own
NAME_RE = re.compile(r'^([A-Z]+\.)?(root|spine|main|head|limb\.[A-Z]+|leg|arm|wing|tail)(\..+)?$')


def tag_rig(arm_data):
    """mark an armature data block as made by Quick Rig (rig description convention, see above)."""
    arm_data[PROP_VERSION] = RIG_VERSION
    arm_data[PROP_PROV] = 'kit'
    arm_data[PROP_ORIGIN] = ORIGIN


def is_quick_rig(arm_ob):
    d = arm_ob.data
    if d.get(PROP_ORIGIN) == ORIGIN:
        return True
    names = [bn.name for bn in d.bones]
    return bool(names) and all(NAME_RE.match(n) for n in names) and PROP_ORIGIN not in d      # legacy rigs without the property


def _roll_target(d):
    y = Vector((0, -1, 0))
    return y if abs(d.normalized().dot(Vector((0, 1, 0)))) < 0.85 else Vector((0, 0, 1))


def create_armature(context, bones, name='Quick Rig', collection=None, in_front=True):
    """returns the armature object. Bone heads/tails of connected bones are taken from the parent's tail."""
    arm = bpy.data.armatures.new(name)
    tag_rig(arm)
    ob = bpy.data.objects.new(name, arm)
    # Review patch: In Front, so the new bones show through the mesh at once (most of them lie inside it: after the click an animator saw
    # no change on the duck). A display flag of the object, plain data that Blender opens the same.
    ob.show_in_front = in_front
    (collection or context.scene.collection).objects.link(ob)
    origin = Vector(bones[0]['head'].tolist())
    ob.location = origin
    vl = context.view_layer
    prev_active = vl.objects.active
    for o in list(context.selected_objects):
        o.select_set(False)
    vl.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    coll = arm.collections.new('Deform')
    ebs = []
    for b in bones:
        eb = arm.edit_bones.new(b['name'])
        h = Vector(b['head'].tolist()) - origin
        t = Vector(b['tail'].tolist()) - origin
        if (t - h).length < 1e-5:
            t = h + Vector((0, 0, 1e-3))
        eb.head, eb.tail = h, t
        eb.head_radius = max(float(b['rh']), 1e-6)
        eb.tail_radius = max(float(b['rt']), 1e-6)
        eb.use_deform = True
        # Review patch: B-Bone display size = half the mean thickness (the default 0.1 m drew boxes four times wider than the tentacle as soon as
        # Quick Bendy Bone switched the armature to B-Bone display)
        eb.bbone_x = eb.bbone_z = max(0.25 * (float(b['rh']) + float(b['rt'])), 1e-4)
        eb.align_roll(_roll_target(t - h))
        coll.assign(eb)
        ebs.append(eb)
    for b, eb in zip(bones, ebs):
        if b['parent'] >= 0:
            eb.parent = ebs[b['parent']]
    for b, eb in zip(bones, ebs):
        if b['parent'] >= 0 and b['connect']:
            p = ebs[b['parent']]
            eb.head = p.tail           # connect: the head is the parent's tail (exact), the tail stays where it is
            eb.use_connect = True
    bpy.ops.object.mode_set(mode='OBJECT')
    ob.select_set(False)
    if prev_active is not None:
        vl.objects.active = prev_active
    return ob


def mesh_world_vertices(ob):
    n = len(ob.data.vertices)
    co = np.empty(n * 3, np.float32)
    ob.data.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3).astype(np.float64)
    M = np.array(ob.matrix_world, np.float64)
    return co @ M[:3, :3].T + M[:3, 3]


def mesh_edges(ob):
    n = len(ob.data.edges)
    e = np.empty(n * 2, np.int32)
    ob.data.edges.foreach_get('vertices', e)
    return e.reshape(-1, 2).astype(np.int64)


def parent_to(ob, arm):
    """parent with the world matrix kept (parent inverse = inverse of the armature matrix)."""
    mw = ob.matrix_world.copy()
    ob.parent = arm
    ob.parent_type = 'OBJECT'
    ob.matrix_parent_inverse = arm.matrix_world.inverted()
    ob.matrix_world = mw


def add_modifier(ob, arm):
    mod = ob.modifiers.new('Armature', 'ARMATURE')
    mod.object = arm
    mod.use_vertex_groups = True
    try:
        ob.modifiers.move(len(ob.modifiers) - 1, 0)     # first in the stack
    except Exception:
        pass
    return mod


def write_groups(ob, bones, idx, w):
    """vertex groups from (idx, w) tables: group name = bone name."""
    used = sorted(set(int(i) for i in np.unique(idx) if i >= 0))
    groups = {}
    for bi in used:
        groups[bi] = ob.vertex_groups.new(name=bones[bi]['name'])
    for bi in used:
        sel = np.where((idx == bi) & (w > 0))
        verts, slot = sel
        weights = w[verts, slot]
        order = np.argsort(weights)
        # group vertices with the same weight in one call (vg.add takes one weight per call); rounding to 1e-4
        # keeps the number of calls small
        wr = np.round(weights, 4)
        for val in np.unique(wr):
            vs = verts[wr == val]
            if val > 0:
                groups[bi].add([int(v) for v in vs], float(val), 'REPLACE')


def bind_smooth(objects, arm, bones, blend=1.2):
    out = {}
    for ob in objects:
        V = mesh_world_vertices(ob)
        idx, w = W.smooth_weights(V, bones, blend)
        write_groups(ob, bones, idx, w)
        parent_to(ob, arm)
        add_modifier(ob, arm)
        out[ob.name] = (idx, w)
    return out


def bind_rigid(objects, arm, bones):
    out = {}
    for ob in objects:
        V = mesh_world_vertices(ob)
        lab = W.shell_labels(len(V), mesh_edges(ob))
        idx, w = W.rigid_weights(V, bones, lab)
        write_groups(ob, bones, idx, w)
        parent_to(ob, arm)
        add_modifier(ob, arm)
        out[ob.name] = (idx, w)
    return out


def bind_pieces(objects, arm, bones, vertex_bone):
    """Round 2, point 5: rigid weights for an assembly of parts (pieces.py): every vertex gets weight 1 on the bone of its part. vertex_bone is the
    bone index per vertex of the objects' evaluated meshes, concatenated in the order of `objects`; when an object's original mesh has another vertex count
    (a modifier that changes it) the object falls back to rigid weights by the nearest bone."""
    out = {}
    off = 0
    dg = bpy.context.evaluated_depsgraph_get()
    for ob in objects:
        n_eval = len(ob.evaluated_get(dg).data.vertices)
        n = len(ob.data.vertices)
        if n == n_eval:
            vb = vertex_bone[off:off + n]
            idx = -np.ones((n, 4), int)
            w = np.zeros((n, 4))
            idx[:, 0] = vb
            w[:, 0] = 1.0
        else:
            V = mesh_world_vertices(ob)
            idx, w = W.rigid_weights(V, bones, W.shell_labels(len(V), mesh_edges(ob)))
        off += n_eval
        write_groups(ob, bones, idx, w)
        parent_to(ob, arm)
        add_modifier(ob, arm)
        out[ob.name] = (idx, w)
    return out


def group_weight_sums(ob):
    """per vertex sum of weights over the groups that match a bone of the armature (for the Automatic check)."""
    n = len(ob.data.vertices)
    s = np.zeros(n)
    for i, v in enumerate(ob.data.vertices):
        s[i] = sum(g.weight for g in v.groups)
    return s


def bind_automatic(context, objects, arm, bones):
    """Blender's own automatic weights (bone heat). Returns the list of objects that could not get them (all vertices
    must have a weight; otherwise that object is cleaned and the caller falls back to bind_smooth for it)."""
    failed = []
    vl = context.view_layer
    for o in context.selected_objects:
        o.select_set(False)
    for ob in objects:
        ob.select_set(True)
    arm.select_set(True)
    vl.objects.active = arm
    try:
        with context.temp_override(active_object=arm, object=arm, selected_objects=list(objects) + [arm],
                                   selected_editable_objects=list(objects) + [arm]):
            bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    except Exception:
        failed = list(objects)
    for ob in objects:
        ok = ob.parent == arm and any(m.type == 'ARMATURE' and m.object == arm for m in ob.modifiers)
        if ok:
            s = group_weight_sums(ob)
            ok = bool(len(s) and (s > 1e-6).all())
        if not ok and ob not in failed:
            failed.append(ob)
    for ob in failed:
        for m in [m for m in ob.modifiers if m.type == 'ARMATURE' and m.object == arm]:
            ob.modifiers.remove(m)
        for g in [g for g in ob.vertex_groups if g.name in {b['name'] for b in bones}]:
            ob.vertex_groups.remove(g)
        if ob.parent == arm:
            mw = ob.matrix_world.copy()
            ob.parent = None
            ob.matrix_world = mw
    # Blender's heat weights are not normalised (the Armature modifier normalises when it deforms); the vertex groups of the bones are normalised here
    # so that every vertex of every method has weights that sum to 1
    for ob in objects:
        if ob not in failed:
            try:
                vl.objects.active = ob
                with context.temp_override(active_object=ob, object=ob):
                    bpy.ops.object.vertex_group_normalize_all(group_select_mode='BONE_DEFORM', lock_active=False)
            except Exception:
                pass
    for o in context.selected_objects:
        o.select_set(False)
    return failed


# ------------------------------------------------------------------------------------------------
def rig_of(ob):
    """the armature object that a mesh uses through an Armature modifier and that Quick Rig made (data property, legacy: bone name prefixes), or None."""
    for m in ob.modifiers:
        if m.type == 'ARMATURE' and m.object is not None and m.object.type == 'ARMATURE' and is_quick_rig(m.object):
            return m.object
    return None


def _custom_shapes(arm_ob):
    return {pb.custom_shape for pb in arm_ob.pose.bones if pb.custom_shape is not None}


def remove_rig(ob):
    """remove the armature made for the mesh `ob`: its modifier, the groups named after its (deform) bones, the armature object (when no other mesh
    still uses it) and the bone shape object of Quick Bendy Bone (`BendyShape.Circle`) when nothing else uses it any more. Returns
    (armature name, groups removed) or None."""
    arm = rig_of(ob)
    if arm is None:
        return None
    names = {b.name for b in arm.data.bones if b.use_deform}
    for m in [m for m in ob.modifiers if m.type == 'ARMATURE' and m.object == arm]:
        ob.modifiers.remove(m)
    n = 0
    for g in [g for g in ob.vertex_groups if g.name in names]:
        ob.vertex_groups.remove(g)
        n += 1
    if ob.parent == arm:
        mw = ob.matrix_world.copy()
        ob.parent = None
        ob.matrix_world = mw
    users = [o for o in bpy.data.objects if o != arm and any(m.type == 'ARMATURE' and m.object == arm for m in o.modifiers)]
    aname = arm.name
    if not users:
        shapes = _custom_shapes(arm)
        data = arm.data
        bpy.data.objects.remove(arm, do_unlink=True)
        if data.users == 0:
            bpy.data.armatures.remove(data)
        for sh in shapes:
            still = any(pb.custom_shape == sh for o in bpy.data.objects if o.type == 'ARMATURE' for pb in o.pose.bones)
            # Review patch (round 2 review): only the shape object the sister prototype makes (Quick Bendy Bone, `BendyShape.Circle`, see its rig.SHAPE_NAME).
            # Before, every bone shape that nothing else used went, also an object of the user's own (measured: a mesh `MyWidget` set as a bone shape was deleted).
            if not sh.name.startswith(BENDY_SHAPE_PREFIX):
                continue
            if not still and sh.name in bpy.data.objects:
                colls = list(sh.users_collection)
                me = sh.data
                bpy.data.objects.remove(sh, do_unlink=True)
                if me is not None and me.users == 0:
                    (bpy.data.meshes if isinstance(me, bpy.types.Mesh) else bpy.data.curves).remove(me)
                for c in colls:
                    if c != bpy.context.scene.collection and not c.objects and not c.children and c.users <= 1:
                        bpy.data.collections.remove(c)
    return aname, n
