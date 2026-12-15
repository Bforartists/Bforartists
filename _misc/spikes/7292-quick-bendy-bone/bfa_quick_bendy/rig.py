# SPDX-License-Identifier: GPL-2.0-or-later
"""Quick Bendy Bone (#7292), the writer: turns a recipe plan into ordinary Blender data.

Purpose
    Reads the armature, asks recipe.py for a plan, and writes it: edit bones (convert / grow), Stretch To
    constraints, bone collections, custom shapes, bone colours and merged vertex groups. Also the
    Remove and Edit-settings paths. Everything written is plain data (bones, constraints, bone
    collections, vertex groups): the file opens and renders the same in plain Blender.

How it connects
    ops.py calls `convert()`, `grow()`, `remove()` and `set_settings()` from the operators.
    recipe.py (no bpy) decides, this file only writes. NATIVE_NEEDS.md lists what a C++ port has to do
    here by hand (edit bones live only in Edit Mode, constraints only on pose bones, so Python switches
    modes in the middle; native code would use ED_armature_from_edit and BKE_pose_channel_ensure).

Order of writing, and why
    1. Edit Mode: bones are created and old ones removed (edit bones exist only here).
    2. Object Mode: constraints, custom shapes (pose bones exist only after Edit Mode was left), vertex groups
       (mesh data, independent of the mode) and the F-curves of the replaced bones.
    3. Back to Edit Mode, where convert() ends; ops.py then goes on to Pose Mode (a memfile undo step, see ops.py).

Keys (round 2)
    Old bone i that becomes exactly unit i (Units: Per Bone, or a Number equal to the bone count) hands its
    F-curves to the control at its head. The controls are chained like the old bones (control i is the child of control
    i-1, at the same joint), so the armature-space motion of the chain stays the same when the local transform
    is re-expressed in the control's rest frame: with W = rest(control)^-1 x rest(old bone) (a pure rotation, both
    frames share the joint), location' = W x location, rotation' = W x rotation x W^-1. A curve set whose W is the
    identity is only renamed (any rotation mode, scale and curve modifiers survive); otherwise the rotation and
    location are sampled at every whole frame between the first and last key into quaternion / location curves
    (linear keys). Scale keys are only moved when W is the identity. Where bones are merged into one unit, nothing
    can be moved: the operator warns and names the bones.

Limits
    Animation curves, drivers and constraints that point at the OLD chain bones are not moved to the new
    bones except as described under Keys; the operator reports a warning when it finds constraints, drivers or keys using
    an old bone name. Only the active action of the armature object is looked at (no NLA strips, no other actions).
"""
import math
import re

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

from . import recipe

SHAPE_NAME = "BendyShape.Circle"
SHAPES_COLL = "Bendy Shapes"
COLL_CTRL = "Bendy Controls"
COLL_DEFORM = "Bendy Deform"
STRETCH_NAME = "Bendy Stretch"
CTRL_PALETTE = 'THEME04'          # green: visible without a custom colour set


# ---------------------------------------------------------------- reading

def snap_armature(arm):
    """Armature space snapshot of all edit bones (must be in Edit Mode)."""
    out = {}
    for eb in arm.edit_bones:
        m = eb.matrix
        # Many rigs (Mixamo style) parent each bone to the previous one without the Connected flag although the head
        # sits exactly on the parent's tail. That is a chain too: count a gap under 0.2 % of the parent's length as connected.
        conn = eb.use_connect
        if eb.parent and not conn:
            gap = (eb.head - eb.parent.tail).length
            conn = gap < max(1e-5, 0.002 * eb.parent.length)
        out[eb.name] = recipe.BoneSnap(eb.name, eb.head, eb.tail, m.col[2].xyz,
                                       eb.parent.name if eb.parent else None, conn)
    return out


def bound_meshes(arm_ob):
    """Mesh objects deformed by this armature (Armature modifier pointing at it)."""
    res = []
    for ob in bpy.data.objects:
        if ob.type != 'MESH':
            continue
        for m in ob.modifiers:
            if m.type == 'ARMATURE' and m.object == arm_ob:
                res.append(ob)
                break
    return res


def is_control(arm, name):
    """A control is a bone some other bone uses as B-Bone custom handle."""
    bones = arm.edit_bones if arm.is_editmode else arm.bones
    for b in bones:
        if b.name != name and (b.bbone_custom_handle_start and b.bbone_custom_handle_start.name == name
                               or b.bbone_custom_handle_end and b.bbone_custom_handle_end.name == name):
            return True
    return False


def is_bendy(bone):
    return bone.bbone_segments > 1


def measure_radius(arm_ob, meshes, snaps, names):
    """Median distance of the vertices that are mainly weighted to the chain to the chain's centre line, metres.
    Returns 0.0 when there is no bound mesh (then Auto segments falls back to 8)."""
    if not meshes:
        return 0.0
    pts = [snaps[names[0]].head] + [snaps[n].tail for n in names]
    a = np.array([list(p) for p in pts[:-1]])
    b = np.array([list(p) for p in pts[1:]])
    ab = b - a
    ab2 = np.maximum((ab * ab).sum(1), 1e-18)
    inv_arm = arm_ob.matrix_world.inverted()
    chunks = []
    nameset = set(names)
    for ob in meshes:
        gidx = {vg.index for vg in ob.vertex_groups if vg.name in nameset}
        if not gidx:
            continue
        me = ob.data
        vi = []
        for v in me.vertices:
            w = 0.0
            for g in v.groups:
                if g.group in gidx:
                    w += g.weight
            if w > 0.5:
                vi.append(v.index)
        if not vi:
            continue
        if len(vi) > 4000:
            vi = vi[::max(1, len(vi) // 4000)]
        m = inv_arm @ ob.matrix_world
        chunks.append(np.array([list(m @ me.vertices[i].co) for i in vi]))
    if not chunks:
        return 0.0
    P = np.concatenate(chunks)
    d = np.full(len(P), 1e18)
    for i in range(len(a)):
        t = np.clip(((P - a[i]) @ ab[i]) / ab2[i], 0.0, 1.0)
        q = a[i] + t[:, None] * ab[i]
        d = np.minimum(d, np.linalg.norm(P - q, axis=1))
    return float(np.median(d))


# ---------------------------------------------------------------- shapes, collections

def _find_layer_collection(lc, coll):
    if lc.collection == coll:
        return lc
    for c in lc.children:
        r = _find_layer_collection(c, coll)
        if r:
            return r
    return None


def ensure_shape():
    """Circle (ring around the bone's Y axis) in a hidden collection; reused when it exists."""
    ob = bpy.data.objects.get(SHAPE_NAME)
    if ob:
        return ob
    import math
    n = 32
    me = bpy.data.meshes.new(SHAPE_NAME)
    verts = [(math.cos(2 * math.pi * i / n), 0.0, math.sin(2 * math.pi * i / n)) for i in range(n)]
    edges = [(i, (i + 1) % n) for i in range(n)]
    me.from_pydata(verts, edges, [])
    ob = bpy.data.objects.new(SHAPE_NAME, me)
    coll = bpy.data.collections.get(SHAPES_COLL)
    if coll is None:
        coll = bpy.data.collections.new(SHAPES_COLL)
        bpy.context.scene.collection.children.link(coll)
    coll.objects.link(ob)
    coll.hide_viewport = True
    coll.hide_render = True
    for sc in bpy.data.scenes:
        for vl in sc.view_layers:
            lc = _find_layer_collection(vl.layer_collection, coll)
            if lc:
                lc.exclude = True
    return ob


def ensure_bone_collection(arm, name):
    c = arm.collections.get(name)
    return c if c else arm.collections.new(name)


# ---------------------------------------------------------------- edit-bone writing

def _make_bone(ebs, name, head, tail, zref):
    eb = ebs.new(name)
    eb.head = Vector(head)
    eb.tail = Vector(tail)
    eb.align_roll(zref)       # same twist as the old chain: the bone's Z axis points where the old Z pointed
    return eb


def _nearest_new(created, point, prefer_ctrl=True):
    """Name of the created bone whose head-tail segment is nearest to `point`. A control wins a tie, so
    something that hung on a joint now hangs on the control that sits there."""
    best, bd = None, 1e18
    for name, head, tail, is_ctrl in created:
        ab = tail - head
        t = max(0.0, min(1.0, (point - head).dot(ab) / max(ab.length_squared, 1e-18)))
        d = (point - (head + ab * t)).length
        if d < bd - 1e-6 or (abs(d - bd) <= 1e-6 and is_ctrl and prefer_ctrl):
            best, bd = name, d
    return best


def _write_plan_edit(arm_ob, plan, p, radius, created, ctrl_parent=None, reuse_head_ctrl=None):
    """Create the edit bones of one plan. `created` collects (name, head, tail, is_ctrl) of every new bone.
    ctrl_parent: edit bone name the first control hangs from (None = chain root)."""
    arm = arm_ob.data
    ebs = arm.edit_bones
    ctrl_coll = ensure_bone_collection(arm, COLL_CTRL) if p.controls else None
    def_coll = ensure_bone_collection(arm, COLL_DEFORM)
    thick = radius if radius > 0 else plan.length / 40.0
    disp = max(thick * 0.5, 1e-4)
    handle = {'TANGENT': 'TANGENT', 'ABSOLUTE': 'ABSOLUTE', 'AUTOMATIC': 'AUTO'}[p.handle_type]
    ctrls = []
    if p.controls:
        for j, b in enumerate(plan.bounds):
            if reuse_head_ctrl and j == 0:
                ctrls.append(ebs[reuse_head_ctrl])
                continue
            eb = _make_bone(ebs, b.name, b.pos, b.pos + b.tangent * max(b.ctrl_len, 1e-4), b.zref)
            eb.use_deform = False
            eb.bbone_x = eb.bbone_z = disp * 0.6
            eb.color.palette = CTRL_PALETTE
            ctrl_coll.assign(eb)
            if j == 0:
                if ctrl_parent:
                    eb.parent = ebs[ctrl_parent]
                    eb.use_connect = False
            else:
                eb.parent = ctrls[j - 1]
                eb.use_connect = False
            ctrls.append(eb)
            created.append((eb.name, Vector(eb.head), Vector(eb.tail), True))
    prev = None
    for u in plan.units:
        b0, b1 = plan.bounds[u.b0], plan.bounds[u.b1]
        chord = b1.pos - b0.pos
        zr = (b0.zref + b1.zref)
        eb = _make_bone(ebs, u.name, b0.pos, b1.pos, recipe._perp(zr, chord.normalized()))
        eb.use_deform = True
        eb.bbone_segments = u.segments
        eb.bbone_x = eb.bbone_z = disp
        eb.bbone_easein = u.ease_in           # fitted to the old chain by recipe.plan_chain when Follow Chain Curve is on
        eb.bbone_easeout = u.ease_out
        eb.bbone_mapping_mode = 'CURVED'      # vertices pick their segment along the curve, not along the straight chord
        def_coll.assign(eb)
        if p.controls:
            eb.parent = ctrls[u.b0]
            eb.use_connect = False
            eb.bbone_handle_type_start = handle
            eb.bbone_handle_type_end = handle
            if handle != 'AUTO':
                eb.bbone_custom_handle_start = ctrls[u.b0]
                eb.bbone_custom_handle_end = ctrls[u.b1]
        else:
            # no controls: a plain connected chain of bendy bones whose handles are their neighbours
            eb.bbone_handle_type_start = 'AUTO'
            eb.bbone_handle_type_end = 'AUTO'
            if prev is not None:
                eb.parent = prev
                eb.use_connect = True
            elif ctrl_parent:
                eb.parent = ebs[ctrl_parent]
                eb.use_connect = False
        prev = eb
        created.append((eb.name, Vector(eb.head), Vector(eb.tail), False))
    return ctrls


# ---------------------------------------------------------------- pose-level writing (Object Mode)

def _write_pose(arm_ob, plans, p, shape, radii):
    arm = arm_ob.data
    pose = arm_ob.pose
    for plan, radius in zip(plans, radii):
        thick = radius if radius > 0 else plan.length / 40.0
        if p.controls:
            for b in plan.bounds:
                pb = pose.bones.get(b.name)
                if pb is None or pb.custom_shape:
                    continue
                pb.custom_shape = shape
                pb.use_custom_shape_bone_size = False
                r = max(thick * 1.6, 1e-3)
                pb.custom_shape_scale_xyz = (r, r, r)
        for u in plan.units:
            pb = pose.bones[u.name]
            if p.controls and p.stretch:
                con = pb.constraints.new('STRETCH_TO')
                con.name = STRETCH_NAME
                con.target = arm_ob
                con.subtarget = plan.bounds[u.b1].name
                con.rest_length = u.length
                con.volume = 'VOLUME_XZX' if p.keep_volume else 'NO_VOLUME'
                con.keep_axis = 'PLANE_X'
    if arm.display_type != 'BBONE':
        arm.display_type = 'BBONE'


# ---------------------------------------------------------------- vertex groups

def remap_weights(arm_ob, plans, meshes):
    """Merge/rename the old bones' vertex groups into the new bendy bones' groups (sum, shared by the
    plan's fractions). Total weight per vertex is kept, so rest pose does not move."""
    for ob in meshes:
        vgs = ob.vertex_groups
        lookup = {}
        for pi, plan in enumerate(plans):
            for n in plan.old_names:
                g = vgs.get(n)
                if g is not None:
                    lookup[g.index] = (pi, n)
        if not lookup:
            continue
        acc = {}
        for v in ob.data.vertices:
            for g in v.groups:
                key = lookup.get(g.group)
                if key is None:
                    continue
                pi, n = key
                for ui, f in plans[pi].weight_fractions[n]:
                    d = acc.setdefault((pi, ui), {})
                    d[v.index] = d.get(v.index, 0.0) + g.weight * f
        for (pi, ui), d in sorted(acc.items()):
            name = plans[pi].units[ui].name
            vg = vgs.get(name) or vgs.new(name=name)
            for vi, w in d.items():
                vg.add([vi], min(w, 1.0), 'REPLACE')
        for pi, plan in enumerate(plans):
            for n in plan.old_names:
                g = vgs.get(n)
                if g is not None:
                    vgs.remove(g)


# ---------------------------------------------------------------- operations

def _set_mode(arm_ob, mode):
    bpy.context.view_layer.objects.active = arm_ob
    if arm_ob.mode != mode:
        bpy.ops.object.mode_set(mode=mode)


def _select_only(arm, names, active):
    for eb in arm.edit_bones:
        eb.select = eb.select_head = eb.select_tail = False
    for n in names:
        eb = arm.edit_bones.get(n)
        if eb:
            eb.select = eb.select_head = eb.select_tail = True
    if active and active in arm.edit_bones:
        arm.edit_bones.active = arm.edit_bones[active]


def _warn_references(arm_ob, old_names, report, moved=()):
    """Constraints, drivers and keys that name an old bone are not moved (except the keys in `moved`, see move_keys): say so."""
    old = set(old_names)
    hits = []
    for pb in arm_ob.pose.bones:
        for c in pb.constraints:
            if getattr(c, 'target', None) == arm_ob and getattr(c, 'subtarget', '') in old:
                hits.append("%s > %s" % (pb.name, c.name))
    if arm_ob.animation_data:
        for d in arm_ob.animation_data.drivers:
            if any('"%s"' % n in d.data_path for n in old):
                hits.append("driver " + d.data_path)
    if hits:
        report('WARNING', "Constraints or drivers still point at the replaced bones (not moved): " + ", ".join(hits[:6]))
    # keys on replaced bones that move_keys does not take over stay on the old names and no longer move anything (measured
    # on a keyed 6-bone chain: the mesh at a keyed frame was 1.69 m from the keyed pose): say so, with the way out
    keyed = sorted({m.group(1) for m in (_BONE_PATH.match(fc.data_path) for fc in _action_fcurves(arm_ob)) if m and m.group(1) in old}
                   - set(moved))
    if keyed:
        report('WARNING', "Keys on the replaced bones are NOT moved to the new bones and are lost: " + ", ".join(keyed[:8])
               + (" ..." if len(keyed) > 8 else "") + ". Keys follow only with Units: Per Bone (one unit per old bone)")


def _action_fcurves(ob):
    """F-curves of the object's action (legacy list or the channel bag of the assigned slot), [] without one."""
    ad = ob.animation_data
    act = ad.action if ad else None
    if act is None:
        return []
    if hasattr(act, "fcurves"):
        return list(act.fcurves)
    from bpy_extras import anim_utils
    cb = anim_utils.action_get_channelbag_for_slot(act, ad.action_slot)
    return list(cb.fcurves) if cb else []


# ---------------------------------------------------------------- keys (F-curves of replaced bones)

_BONE_PATH = re.compile(r'^pose\.bones\["(.+?)"\]\.(\w+)$')


def _fcurve_api(ob):
    """(fcurves collection, groups collection or None) of the object's action: the action itself (legacy) or the channel bag of
    the assigned slot (Blender 4.4 and later layered actions). (None, None) when the object has no action."""
    ad = ob.animation_data
    act = ad.action if ad else None
    if act is None:
        return None, None
    if hasattr(act, "fcurves"):
        return act.fcurves, act.groups
    from bpy_extras import anim_utils
    cb = anim_utils.action_get_channelbag_for_slot(act, ad.action_slot)
    return (cb.fcurves, cb.groups) if cb else (None, None)


def capture_static_pose(arm_ob, names):
    """Pose values of the old bones (they are gone after the conversion): rotation mode and the static transform."""
    out = {}
    for n in names:
        pb = arm_ob.pose.bones.get(n)
        if pb is None:
            continue
        out[n] = dict(mode=pb.rotation_mode, loc=Vector(pb.location), quat=Quaternion(pb.rotation_quaternion),
                      euler=Euler(pb.rotation_euler, pb.rotation_euler.order), axis=tuple(pb.rotation_axis_angle),
                      scale=Vector(pb.scale))
    return out


def _old_local(static, chan, f):
    """Old bone's local transform at frame f: static values overridden by whatever curves exist. (loc, quaternion, scale)."""
    def val(prop, base):
        v = list(base)
        for i, fc in chan.get(prop, {}).items():
            v[i] = fc.evaluate(f)
        return v
    loc = Vector(val('location', static['loc']))
    sc = Vector(val('scale', static['scale']))
    mode = static['mode']
    if mode == 'QUATERNION':
        q = Quaternion(val('rotation_quaternion', static['quat']))
        if q.magnitude > 1e-12:
            q.normalize()
    elif mode == 'AXIS_ANGLE':
        a = val('rotation_axis_angle', static['axis'])
        ax = Vector(a[1:4])
        q = Quaternion(ax, a[0]) if ax.length > 1e-12 else Quaternion()
    else:
        q = Euler(val('rotation_euler', tuple(static['euler'])), mode).to_quaternion()
    return loc, q, sc


def move_keys(arm_ob, key_moves, statics, report):
    """Hand the F-curves of replaced bones to their new controls. key_moves: {old bone: (new bone name, W as 3x3 Matrix)}.
    Returns the set of old bone names whose keys were moved. Call in Object Mode after the new pose bones exist."""
    fcs, groups = _fcurve_api(arm_ob)
    if fcs is None or not key_moves:
        return set()
    by_bone = {}
    for fc in list(fcs):
        m = _BONE_PATH.match(fc.data_path)
        if m and m.group(1) in key_moves:
            by_bone.setdefault(m.group(1), []).append((m.group(2), fc))
    moved, notes = set(), []
    baked = set()          # review patch: bones whose keys were sampled (one key per frame), reported to the user
    for old, items in by_bone.items():
        new, W = key_moves[old]
        st = statics[old]
        pb = arm_ob.pose.bones[new]
        wq = W.to_quaternion()
        identity = wq.angle < 1e-5
        chan = {}
        for prop, fc in items:
            chan.setdefault(prop, {})[fc.array_index] = fc

        def target_group(name):
            if groups is None:
                return None
            g = groups.get(name)
            return g if g is not None else groups.new(name)
        if identity:
            # same frame: only the name changes, so any rotation mode, scale curves and modifiers stay as they were
            pb.rotation_mode = st['mode']
            pb.location, pb.rotation_quaternion, pb.rotation_euler = st['loc'], st['quat'], st['euler']
            pb.rotation_axis_angle, pb.scale = st['axis'], st['scale']
            g = target_group(new)
            for prop, fc in items:
                fc.data_path = 'pose.bones["%s"].%s' % (new, prop)
                if g is not None:
                    fc.group = g
            moved.add(old)
            continue
        # different rest frame: re-express location and rotation in the control's frame, sampled at every whole frame
        rot_prop = {'QUATERNION': 'rotation_quaternion', 'AXIS_ANGLE': 'rotation_axis_angle'}.get(st['mode'], 'rotation_euler')
        anim_rot, anim_loc = rot_prop in chan, 'location' in chan
        other = [p for p in chan if p not in (rot_prop, 'location')]
        if 'scale' in other:
            notes.append("%s: scale keys are not moved (the control has another rest frame)" % old)
        if [p for p in other if p != 'scale']:
            notes.append("%s: keys on %s are not moved" % (old, ", ".join(sorted(p for p in other if p != 'scale'))))
        if any(len(fc.modifiers) for _, fc in items):
            notes.append("%s: curve modifiers (cycles, noise) are not carried to the sampled keys" % old)
        used = [fc for p, d in chan.items() if p in (rot_prop, 'location') for fc in d.values()]
        if not used:
            continue
        frames = sorted({kp.co[0] for fc in used for kp in fc.keyframe_points})
        lo, hi = frames[0], frames[-1]
        allf = sorted(set(frames) | {float(i) for i in range(int(math.ceil(lo)), int(math.floor(hi)) + 1)})
        pb.rotation_mode = 'QUATERNION'
        loc0, q0, _sc = _old_local(st, {}, 0.0)
        pb.location = W @ loc0
        q0w = wq @ q0 @ wq.conjugated()
        pb.rotation_quaternion = q0w
        g = target_group(new)
        rows_q, rows_l, prev = [], [], None
        for f in allf:
            loc, q, _sc = _old_local(st, chan, f)
            qn = wq @ q @ wq.conjugated()
            if prev is not None and qn.dot(prev) < 0:
                qn.negate()                      # same rotation, the nearer sign: no long way round between samples
            prev = qn
            rows_q.append(tuple(qn))
            rows_l.append(tuple(W @ loc))

        def write(prop, n_idx, rows):
            for i in range(n_idx):
                fc = fcs.new('pose.bones["%s"].%s' % (new, prop), index=i)
                if g is not None:
                    fc.group = g
                fc.keyframe_points.add(len(allf))
                for k, (f, r) in enumerate(zip(allf, rows)):
                    kp = fc.keyframe_points[k]
                    kp.co = (f, r[i])
                    kp.interpolation = 'LINEAR'
                fc.update()
        if anim_rot:
            write('rotation_quaternion', 4, rows_q)
        if anim_loc:
            write('location', 3, rows_l)
        for prop, fc in items:
            if prop in (rot_prop, 'location'):
                fcs.remove(fc)
        moved.add(old)
        baked.add(old)
    # empty groups of the old bones
    if groups is not None:
        for g in list(groups):
            if g.name in key_moves and not any(fc.group == g for fc in fcs):
                try:
                    groups.remove(g)
                except Exception:
                    pass
    for n in notes:
        report('WARNING', n)
    if baked:
        # review patch: an animator must know that the keys are no longer the ones they set (a key on every frame, linear,
        # quaternion rotation): on the s12 chain 4 Bezier keys became 30 linear keys per curve
        report('WARNING', "Keys of %d bone(s) were re-sampled to one key per frame (quaternion rotation), because their control "
                          "turns differently from the old bone: %s" % (len(baked), ", ".join(sorted(baked)[:6]) + (" ..." if len(baked) > 6 else "")))
    return moved


def convert(arm_ob, p, report, sel_names=None):
    """Convert the selected chains (arm_ob must be in Edit Mode). Returns the list of ChainPlans, or [].
    sel_names: names of the bones to convert; the operator passes the POSE selection when it started in Pose Mode (the
    edit-bone flags are a different selection in Blender 5: round 1 converted the wrong bones from Pose Mode). None = the
    edit-bone selection. In Edit Mode a bone counts as selected when it is flagged or both its ends are (Blender's own rule)."""
    arm = arm_ob.data
    snaps = snap_armature(arm)
    if sel_names is None:
        sel = {eb.name for eb in arm.edit_bones
               if (eb.select or (eb.select_head and eb.select_tail)) and not eb.hide}
    else:
        sel = {n for n in sel_names if n in arm.edit_bones and not arm.edit_bones[n].hide}
    if arm.use_mirror_x or (sel_names is not None and arm_ob.pose.use_mirror_x):
        import bpy.utils
        for n in list(sel):
            f = bpy.utils.flip_name(n)
            if f != n and f in snaps:
                sel.add(f)
    # review patch: bones that already belong to a unit with controls (a control, or a bone with custom handles) are not
    # converted again. Before, an explicit Convert on a converted chain made units of the controls and of the bendy
    # bones (6 plain bones: 7 bones after the first run, 49 bones and 21 Stretch To after the second).
    handles = set()
    for eb in arm.edit_bones:
        for h in (eb.bbone_custom_handle_start, eb.bbone_custom_handle_end):
            if h is not None:
                handles.add(h.name)
    done = {n for n in sel if n in handles or arm.edit_bones[n].bbone_custom_handle_start is not None
            or arm.edit_bones[n].bbone_custom_handle_end is not None}
    if done:
        sel -= done
        report('WARNING', "%d selected bone(s) already belong to a bendy unit and were left as they are" % len(done))
    if not sel:
        report('ERROR', "Select the bones of a chain first")
        return []
    meshes = bound_meshes(arm_ob) if p.keep_weights else []
    chains = recipe.find_chains(snaps, sel)
    taken = set(snaps.keys())
    plans, radii = [], []
    for ch in chains:
        r = measure_radius(arm_ob, bound_meshes(arm_ob), snaps, ch['names'])
        radii.append(r)
        plans.append(recipe.plan_chain(snaps, ch, p, r, taken))

    all_old = {n for pl in plans for n in pl.old_names}
    old_to_plan = {n: i for i, pl in enumerate(plans) for n in pl.old_names}
    # what the keys need, while the old bones still exist: their rest frames and their static pose
    old_rest = {n: arm.edit_bones[n].matrix.to_3x3().copy() for n in all_old}
    statics = capture_static_pose(arm_ob, all_old)
    created_by_plan = []
    new_names = []
    for pi, (plan, r) in enumerate(zip(plans, radii)):
        created = []
        parent = plan.attach
        if parent in all_old:
            # the chain hangs off another converted chain: nearest new bone of that chain at the joint
            parent = _nearest_new(created_by_plan[old_to_plan[parent]], snaps[plan.old_names[0]].head)
        _write_plan_edit(arm_ob, plan, p, r, created, ctrl_parent=parent)
        if plan.attach_connected and p.controls and plan.attach not in all_old:
            pass   # a root control stays unconnected: it is a handle, not part of a connected chain
        created_by_plan.append(created)
        new_names += [c[0] for c in created]

    # bones that hung on the old chain and are not part of it: re-parent to the nearest new bone, they stay where they are
    for eb in list(arm.edit_bones):
        if eb.name in all_old or eb.name in new_names:
            continue
        if eb.parent and eb.parent.name in all_old:
            tgt = _nearest_new(created_by_plan[old_to_plan[eb.parent.name]], Vector(eb.head))
            # disconnect BEFORE changing the parent: a connected bone snaps its head to the new parent's tail
            eb.use_connect = False
            eb.parent = arm.edit_bones[tgt]
    # keys: a plan whose units are exactly its old bones (and that hangs on no other converted chain) can hand its F-curves over.
    # The target is the control at the old bone's head (the bendy bone itself when there are no controls: it IS the old bone).
    key_moves = {}
    for pl in plans:
        if pl.key_map and pl.attach not in all_old:
            for oldn, bi in pl.key_map:
                tgt = pl.bounds[bi].name if p.controls else pl.units[bi].name
                key_moves[oldn] = (tgt, arm.edit_bones[tgt].matrix.to_3x3().inverted() @ old_rest[oldn])
    for n in all_old:
        arm.edit_bones.remove(arm.edit_bones[n])
    lp = plans[-1]
    last = lp.bounds[-1].name if p.controls else lp.units[-1].name     # active = tail end of the last chain
    _select_only(arm, new_names, last)

    mode_after = 'EDIT'
    _set_mode(arm_ob, 'OBJECT')
    shape = ensure_shape() if p.controls else None
    _write_pose(arm_ob, plans, p, shape, radii)
    if p.keep_weights:
        remap_weights(arm_ob, plans, meshes)
    moved = move_keys(arm_ob, key_moves, statics, report)
    if moved:
        report('INFO', "Keys of %d bone(s) moved to their new controls" % len(moved))
    _warn_references(arm_ob, all_old, report, moved)
    _set_mode(arm_ob, mode_after)
    return plans


def _strip_tokens(name):
    base, side = recipe.split_side(name)
    for tok in (".bendy", ".ctrl"):
        if base.endswith(tok):
            base = base[:-len(tok)]
    return base, side


def grow(arm_ob, p, report, from_head=False, length=0.0):
    """Add one unit at the active bone (Edit or Pose Mode, called in Edit Mode). Returns the ChainPlan or None."""
    arm = arm_ob.data
    ebs = arm.edit_bones
    act = ebs.active
    if act is None:
        report('ERROR', "Make a bone active to grow a unit from it")
        return None
    taken = {eb.name for eb in ebs}
    d = act.tail - act.head
    reuse = None
    if p.controls and is_control(arm, act.name):
        # growing from a control: it becomes the head control of the new unit (shared, like a converted chain)
        origin = Vector(act.head)
        if length <= 0:
            for eb in ebs:
                if eb.bbone_custom_handle_end == act:
                    length = (eb.tail - eb.head).length
        if length <= 0:
            length = max(act.length * 5.0, 0.1)
        reuse = act.name
        parent_name = None
    else:
        origin = Vector(act.head if from_head else act.tail)
        if length <= 0:
            length = act.length
        parent_name = act.name
    zref = act.matrix.col[2].xyz
    base, side = _strip_tokens(act.name)
    plan = recipe.plan_grow(origin, d, zref, length, p, base, side, taken, reuse_ctrl=reuse)
    created = []
    # growing from a plain bone: the unit's first control is the child of the active bone
    _write_plan_edit(arm_ob, plan, p, 0.0, created, ctrl_parent=parent_name, reuse_head_ctrl=reuse)
    if reuse is None and not p.controls:
        pass
    # only the new tail end (the tail control, or the bendy bone without controls) is selected and active:
    # pressing the tool again grows the next unit from it and shares that control
    tail = plan.bounds[-1].name if p.controls else plan.units[-1].name
    _select_only(arm, [tail], tail)
    _set_mode(arm_ob, 'OBJECT')
    shape = ensure_shape() if p.controls else None
    _write_pose(arm_ob, [plan], p, shape, [0.0])
    return plan


def pose_selected(pb):
    """Pose-bone selection: PoseBone.select in Blender 5, Bone.select before."""
    return pb.select if hasattr(pb, 'select') else pb.bone.select


def get_selected_bones(context):
    """Names of the selected bones in Edit or Pose Mode.
    Review patch: only bones the user can see. A bone that is selected but sits only in a hidden bone collection was converted
    too (Pose Mode, Tail.002 hidden and selected with Tail.005/.006: 2 chains, 3 bendy bones instead of 1 chain, 2 bendy bones).
    Blender's context lists (visible_bones in Edit Mode, selected_pose_bones in Pose Mode) leave hidden bones out; without them
    (a script without a 3D View context) every selected bone counts, as before."""
    ob = context.object
    if ob.mode == 'EDIT':
        names = [eb.name for eb in ob.data.edit_bones if eb.select or (eb.select_head and eb.select_tail)]
        vis = getattr(context, "visible_bones", None)
        if vis is not None:
            seen = {eb.name for eb in vis if eb.id_data == ob.data}
            names = [n for n in names if n in seen]
        return names
    vis = getattr(context, "selected_pose_bones", None)
    if vis is not None:
        return [pb.name for pb in vis if pb.id_data == ob]
    return [pb.name for pb in ob.pose.bones if pose_selected(pb)]


def set_settings(arm_ob, names, segments=None, ease_in=None, ease_out=None):
    """Change segments / ease on all the given bones that are bendy (segments > 1). Works in Edit and Pose Mode."""
    n = 0
    arm = arm_ob.data
    bones = arm.edit_bones if arm_ob.mode == 'EDIT' else arm.bones
    for name in names:
        b = bones.get(name)
        if b is None or not is_bendy(b):
            continue
        if segments is not None:
            b.bbone_segments = max(recipe.MIN_SEGMENTS, min(recipe.MAX_SEGMENTS, int(segments)))
        if ease_in is not None:
            b.bbone_easein = ease_in
        if ease_out is not None:
            b.bbone_easeout = ease_out
        n += 1
    return n


def remove(arm_ob, names, report):
    """Turn the units among `names` back into plain bones. Called in Edit Mode. Returns the number of units removed.
    Which units: a unit is removed when its bendy bone is selected, or when BOTH its controls are selected. One control
    alone selects nothing, because a shared control belongs to two neighbouring units and removing both would be a surprise
    (round 1 removed both). Selecting three controls in a row removes the two units between them: that is explicit."""
    arm = arm_ob.data
    sel = set(names)
    # Object Mode first: Bone data is current there and the constraints can be removed in the same pass.
    # (Edit-bone references do not survive a mode switch, so none are taken before this point.)
    _set_mode(arm_ob, 'OBJECT')
    units = []
    for b in arm.bones:
        hs = b.bbone_custom_handle_start.name if b.bbone_custom_handle_start else None
        he = b.bbone_custom_handle_end.name if b.bbone_custom_handle_end else None
        if is_bendy(b) and (b.name in sel or (hs is not None and he is not None and hs in sel and he in sel)):
            units.append(b.name)
    if not units:
        if any(is_control(arm, n) for n in sel):
            report('ERROR', "No unit is selected: a control alone does not count. Select the bendy bone, or both controls of one unit")
        else:
            report('ERROR', "Select a bendy bone, or both controls of a unit")
        return 0
    unitset = set(units)
    handles = set()
    keep = set()
    for b in arm.bones:
        for h in (b.bbone_custom_handle_start, b.bbone_custom_handle_end):
            if h is None:
                continue
            if b.name in unitset:
                handles.add(h.name)
    for b in arm.bones:
        if b.name in unitset:
            continue
        for h in (b.bbone_custom_handle_start, b.bbone_custom_handle_end):
            if h is not None and h.name in handles:
                keep.add(h.name)     # a control stays while a bendy bone that is NOT removed still uses it
    gone = handles - keep
    for n in units:
        pb = arm_ob.pose.bones[n]
        for c in list(pb.constraints):
            if c.name == STRETCH_NAME or (c.type == 'STRETCH_TO' and c.subtarget in handles):
                pb.constraints.remove(c)
    _set_mode(arm_ob, 'EDIT')
    ebs = arm.edit_bones

    def resolve_parent(eb):
        p = eb.parent
        conn = eb.use_connect
        guard = 0
        while p is not None and p.name in gone and guard < 100:
            guard += 1
            # a plain bone that now ends exactly at this head continues the chain
            cand = None
            for u in units:
                ub = ebs[u]
                if ub != eb and (ub.tail - eb.head).length < 1e-5:
                    cand = ub
                    break
            if cand is not None:
                return cand, True
            conn = p.use_connect
            p = p.parent
        return p, conn

    plan = []
    for n in units:
        eb = ebs[n]
        plan.append((eb, resolve_parent(eb)))
    # also bones hanging on removed controls
    others = []
    for eb in ebs:
        if eb.name in unitset or eb.name in gone:
            continue
        if eb.parent and eb.parent.name in gone:
            others.append((eb, resolve_parent(eb)))
    for eb, (par, conn) in plan + others:
        head = Vector(eb.head)
        eb.use_connect = False        # before the parent changes, else the head snaps to the new parent's tail
        eb.parent = par
        if conn and par is not None and (par.tail - head).length < 1e-5:
            eb.use_connect = True
    for n in units:
        eb = ebs[n]
        eb.bbone_segments = 1
        eb.bbone_handle_type_start = 'AUTO'
        eb.bbone_handle_type_end = 'AUTO'
        eb.bbone_custom_handle_start = None
        eb.bbone_custom_handle_end = None
        eb.bbone_easein = 1.0
        eb.bbone_easeout = 1.0
        eb.bbone_mapping_mode = 'STRAIGHT'
        eb.bbone_x = eb.bbone_z = eb.length * 0.1
        for c in list(eb.collections):
            c.unassign(eb)
    # review patch: keys that sit on removed controls (moved there by Units: Per Bone) no longer move anything after Remove
    # (measured: a keyed straight6 converted Per Bone, then Remove: the mesh at a keyed frame 953 mm from the keyed pose, 18 curves
    # left on deleted bones, no message). They are not moved back; say so, Ctrl+Z brings the controls and their keys back.
    keyed_gone = sorted({m.group(1) for m in (_BONE_PATH.match(fc.data_path) for fc in _action_fcurves(arm_ob)) if m and m.group(1) in gone})
    if keyed_gone:
        report('WARNING', "Keys on the removed controls are lost (not moved back to the plain bones): " + ", ".join(keyed_gone[:6])
               + (" ..." if len(keyed_gone) > 6 else "") + ". Ctrl+Z brings them back")
    for g in gone:
        ebs.remove(ebs[g])
    # drop the ".bendy" token again so the plain bones read like plain bones
    taken = {eb.name for eb in ebs}
    for n in units:
        eb = ebs.get(n)
        if eb is None:
            continue
        base, side = recipe.split_side(eb.name)
        if base.endswith(".bendy"):
            taken.discard(eb.name)
            eb.name = recipe.alloc_name(base[:-len(".bendy")], side, taken, first_bare=True)
    _select_only(arm, [ebs[u].name for u in units if u in ebs] or [], None)
    # empty collections and unused shape go too. Collection.bones is only readable outside Edit Mode.
    _set_mode(arm_ob, 'OBJECT')
    for cname in (COLL_CTRL, COLL_DEFORM):
        c = arm.collections.get(cname)
        if c is not None and len(c.bones) == 0:
            arm.collections.remove(c)
    shape = bpy.data.objects.get(SHAPE_NAME)
    if shape is not None:
        used = any(pb.custom_shape == shape for ob in bpy.data.objects if ob.type == 'ARMATURE' for pb in ob.pose.bones)
        if not used:
            sc = bpy.data.collections.get(SHAPES_COLL)
            me = shape.data
            bpy.data.objects.remove(shape)
            bpy.data.meshes.remove(me)
            if sc is not None and not sc.objects:
                bpy.data.collections.remove(sc)
    return len(units)
