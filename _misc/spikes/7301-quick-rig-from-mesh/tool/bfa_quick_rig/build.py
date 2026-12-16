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

# Review patch: names are matched by their chain PREFIX (root, spine, limb.A, with the piece letter), not the full name: Quick Bendy Bone
# renames a converted chain (spine.bendy, spine.ctrl.001), and with the full-name rule Remove no longer saw the rig and a second run was
# refused only by a vertex group clash. Still name-based: a rig whose bones were renamed by hand is not recognised (see REVIEW.md).
NAME_RE = re.compile(r'^([A-Z]+\.)?(root|spine|limb\.[A-Z]+)(\..+)?$')


def _roll_target(d):
    y = Vector((0, -1, 0))
    return y if abs(d.normalized().dot(Vector((0, 1, 0)))) < 0.85 else Vector((0, 0, 1))


def create_armature(context, bones, name='Quick Rig', collection=None):
    """returns the armature object. Bone heads/tails of connected bones are taken from the parent's tail."""
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    # Review patch: In Front, so the new bones show through the mesh at once (most of them lie inside it: after the click an animator saw
    # no change on the duck). A display flag of the object, plain data that Blender opens the same.
    ob.show_in_front = True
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
    """the armature object that a mesh uses through an Armature modifier and that looks like ours, or None."""
    for m in ob.modifiers:
        if m.type == 'ARMATURE' and m.object is not None and m.object.type == 'ARMATURE':
            names = [b.name for b in m.object.data.bones]
            if names and all(NAME_RE.match(n) for n in names):
                return m.object
    return None


def remove_rig(ob):
    """remove the armature made for the mesh `ob`: its modifier, the groups named after its bones, the armature object
    (when no other mesh still uses it). Returns (armature name, groups removed) or None."""
    arm = rig_of(ob)
    if arm is None:
        return None
    names = {b.name for b in arm.data.bones}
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
        data = arm.data
        bpy.data.objects.remove(arm, do_unlink=True)
        if data.users == 0:
            bpy.data.armatures.remove(data)
    return aname, n
