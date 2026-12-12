"""Motion View: editing the pose at one key (v1 core, kept for the v2 key move, slide and insert). No gpu, no events.

What: DragSession turns "put this path point here" into channel values: for a location path, translate the bone; for a tip path, rotate the
bone about its head so the tip aims at the target (a fixed-length bone cannot reach the point itself); optional 2-bone aim for limbs. Values
go through Blender's own local<->pose conversion with the parent pose of the KEY frame taken from the cache, so animated parents, connect,
inherit flags and Rigify rest poses work. refusal() decides before any write whether the keys could move the point at all (locks,
constraints, IK, drivers, bone parents, linked data): v1's review found silent dead keys otherwise.
Every session snapshots the f-curves it will touch (co, handles, types) so cancel is exact.
Also here: safe_update (see its docstring) and retime_key, the shape-preserving key slip.

Native mapping: the transform system (transform_mode_translate / rotate through the pose-bone transform path, with proportional
editing, snapping, constraints and Auto Key respected as a user choice) and the keyframe insert API; the snapshot / restore is the
transform system's cancel and an undo step.
"""
import time
import numpy as np
import bpy
from mathutils import Matrix, Vector, Quaternion, Euler
from . import mv_cache as C

LOC = "location"
# REVIEW: constraints that cannot override the channel being written (a Track To camera can still be moved; a Copy Location bone can still aim)
_ROT_ONLY = {'TRACK_TO', 'DAMPED_TRACK', 'LOCKED_TRACK', 'COPY_ROTATION', 'LIMIT_ROTATION', 'COPY_SCALE', 'LIMIT_SCALE', 'MAINTAIN_VOLUME'}
_LOC_ONLY = {'COPY_LOCATION', 'LIMIT_LOCATION', 'LIMIT_DISTANCE', 'COPY_SCALE', 'LIMIT_SCALE', 'MAINTAIN_VOLUME'}


def _active_con(c):
    return getattr(c, "enabled", not getattr(c, "mute", False)) and c.influence > 0.0


def data_refusal(ob):
    """REVIEW2: keys that cannot be kept or are read at other times.
    - a linked rig (or a library override whose action is still linked): Python wrote the keys of the linked action in memory, the path
      followed, and the edit is lost at the next save / reload (measured: action.is_editable False, 3 channels changed, no error)
    - NLA tweak mode: the action's keys are strip-local; the key points were drawn 10 frames off and a drag landed 100 mm away (r1)"""
    if ob is None:
        return "the object is gone"
    if getattr(ob, "library", None) is not None:
        return "%s is linked from a library: make it local or a library override first" % ob.name
    ad = ob.animation_data
    act = ad.action if ad else None
    if act is not None and (getattr(act, "library", None) is not None or not getattr(act, "is_editable", True)):
        return "the action %s is linked from a library: its keys cannot be saved here" % act.name
    if ad is not None and getattr(ad, "use_tweak_mode", False):
        return "%s is in NLA tweak mode (key times are strip times there): leave tweak mode to edit on the path" % ob.name
    return None


def _M(a):
    return Matrix([list(map(float, r)) for r in np.asarray(a)])


# v2: fc.update() recalculates handles with Blender's rules, and for Free/Aligned keys that is not wanted here: with all three points
# selected a Free key is turned into Aligned and its handle is moved (measured in the probes). safe_update() lets Blender recalculate
# Auto and Vector handles (what a key move needs) and puts every Free / Aligned key back exactly as it was before the call.
_KEEP_TYPES = ('FREE', 'ALIGNED')


def safe_update(fc):
    """fc.update() with the surprises removed. update() recalculates handles with Blender's rules, which here would re-align Aligned handles
    by selection flags, re-type Free keys, and change handle times. Key moves still need it for Auto and Vector handles (they follow the
    moved key), so: let Blender recalculate, then put every key whose both handles are Free or Aligned back exactly as it was (types and
    handle values). Handle, timing and restore writes never call it. The native version calls BKE_fcurve_handles_recalc with the right flags."""
    kp = fc.keyframe_points
    n = len(kp)
    if n == 0:
        fc.update()
        return
    types = [(k.handle_left_type, k.handle_right_type) for k in kp]
    keep = [i for i, (a, b) in enumerate(types) if a in _KEEP_TYPES and b in _KEEP_TYPES]
    if not keep:
        fc.update()
        return
    before = {k: np.empty(n * 2, np.float32) for k in ("co", "handle_left", "handle_right")}
    for k, arr in before.items():
        kp.foreach_get(k, arr)
    fc.update()
    if len(kp) != n:
        return
    now = {k: np.empty(n * 2, np.float32) for k in before}
    for k, arr in now.items():
        kp.foreach_get(k, arr)
    for i in keep:
        if (kp[i].handle_left_type, kp[i].handle_right_type) != types[i]:
            kp[i].handle_left_type, kp[i].handle_right_type = types[i]
        for k in ("handle_left", "handle_right"):
            now[k][2 * i:2 * i + 2] = before[k][2 * i:2 * i + 2]
    for k in ("handle_left", "handle_right"):
        kp.foreach_set(k, now[k])


def tag_fc(fc):
    """foreach_set does not tell the animation system: write one value back to itself so the viewport re-evaluates"""
    try:
        kp = fc.keyframe_points
        if len(kp):
            kp[0].co[1] = kp[0].co[1]
    except Exception:   # foreach_get on an empty / odd curve: nothing to protect
        pass


# ---------------------------------------------------------------------------------------------------------------------
# maths
def bone_basis(ob, a, bone_name, frame, M_world, parent_arm_override=None, base_mats=None):
    """world matrix wanted for a bone at `frame` -> its matrix_basis (local loc/rot/scale), through Blender's own conversion.
    Uses the cached parent pose of that frame, so a parent that is animated is handled."""
    bone = ob.data.bones[bone_name]
    W = a.wmat[frame]
    Winv = np.linalg.inv(W)
    M_arm = _M(Winv @ np.asarray(M_world, np.float32))
    if bone.parent:
        if parent_arm_override is not None:
            P = parent_arm_override
        else:
            P = _M(Winv @ (a.mats[frame][a.bidx[bone.parent.name]] if base_mats is None else base_mats[a.bidx[bone.parent.name]]))
        return bone.convert_local_to_pose(M_arm, bone.matrix_local, parent_matrix=P, parent_matrix_local=bone.parent.matrix_local, invert=True)
    return bone.convert_local_to_pose(M_arm, bone.matrix_local, invert=True)


def aim_rotation(M_world, head_to_tip_old, head_to_tip_new):
    """world matrix rotated about its head by the minimal rotation that takes the old head->tip direction onto the new one"""
    q = Vector(head_to_tip_old).rotation_difference(Vector(head_to_tip_new))
    R = q.to_matrix().to_4x4()
    M = _M(M_world)
    h = M.translation.copy()
    out = R @ M
    out.translation = h
    return out


def solve_two_bone(MU, ML, E, T):
    """analytic 2-bone aim, keeps the bend plane. MU, ML: world matrices of upper and lower bone (4x4); E: effector point rigidly attached
    to the lower bone (world); T: target. Returns (MU', ML', reached)."""
    MU, ML = _M(MU), _M(ML)
    A, J = MU.translation.copy(), ML.translation.copy()
    E, T = Vector(E), Vector(T)
    l1, l2 = (J - A).length, (E - J).length
    axis0 = (E - A).normalized()
    v = J - A
    p0 = v - axis0 * v.dot(axis0)
    to_t = T - A
    dist = to_t.length
    if dist < 1e-9 or l1 < 1e-9 or l2 < 1e-9:
        return MU, ML, False
    dirn = to_t / dist
    d = min(max(dist, abs(l1 - l2) + 1e-4), l1 + l2 - 1e-4)
    reached = abs(d - dist) < 1e-6
    if p0.length < 1e-7:                                   # straight limb: pick any bend side, stable
        p0 = axis0.orthogonal()
    p1 = (axis0.rotation_difference(dirn) @ p0).normalized()
    x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    h = max(l1 * l1 - x * x, 0.0) ** 0.5
    J2 = A + dirn * x + p1 * h
    Ru = (J - A).rotation_difference(J2 - A).to_matrix().to_4x4()
    MU2 = Ru @ MU
    MU2.translation = A
    E1 = A + Ru.to_3x3() @ (E - A)
    Rl = (E1 - J2).rotation_difference((A + dirn * d) - J2).to_matrix().to_4x4()
    ML2 = Rl @ Ru @ ML
    ML2.translation = J2
    return MU2, ML2, reached


def plane_hit(ray_origin, ray_dir, point, normal):
    """mouse ray with the plane through `point` facing the viewer -> world point"""
    ro, rd, p, n = (np.asarray(x, float) for x in (ray_origin, ray_dir, point, normal))
    den = float(rd @ n)
    if abs(den) < 1e-9:
        return p
    t = float((p - ro) @ n) / den
    return ro + rd * t


# ---------------------------------------------------------------------------------------------------------------------
# keys
def _find_fc(ob, path, idx):
    for fc in C.iter_fcurves(ob):
        if fc.data_path == path and fc.array_index == idx:
            return fc
    return None


def bone_fcurves(ob, bone):
    return [fc for fc in C.iter_fcurves(ob) if C.bone_of_path(fc.data_path) == bone]


def snapshot_bone(ob, bone):
    snap = {}
    for fc in bone_fcurves(ob, bone):
        snap[(fc.data_path, fc.array_index)] = fcurve_snapshot(fc)
    return snap


def fcurve_snapshot(fc):
    """Full copy of an f-curve's keys (co, handles, types) for exact cancel and for evaluating the ORIGINAL curve during a gesture."""
    n = len(fc.keyframe_points)
    d = {}
    for k in ("co", "handle_left", "handle_right"):
        arr = np.empty(n * 2, np.float32)
        if n:
            fc.keyframe_points.foreach_get(k, arr)
        d[k] = arr
    d["types"] = [(k.handle_left_type, k.handle_right_type, k.interpolation, k.type) for k in fc.keyframe_points]
    return d


def restore_bone(ob, bone, snap, created):
    """Put a bone's f-curves back exactly (including removing curves and keys that were created). Writes the arrays twice because setting
    types may recalculate handles; no fc.update(): it would re-align / re-type what was just restored."""
    for fc in list(bone_fcurves(ob, bone)):
        key = (fc.data_path, fc.array_index)
        if key not in snap:
            _remove_fc(ob, fc)
            continue
        s = snap[key]
        kp = fc.keyframe_points
        n = len(s["types"])
        while len(kp) > n:
            kp.remove(kp[len(kp) - 1])
        if len(kp) < n:
            kp.add(n - len(kp))
        for k in ("co", "handle_left", "handle_right"):
            kp.foreach_set(k, s[k])
        for kk, (hl, hr, ip, ty) in zip(kp, s["types"]):
            kk.handle_left_type, kk.handle_right_type, kk.interpolation, kk.type = hl, hr, ip, ty
        for k in ("co", "handle_left", "handle_right"):      # types set above may have recalculated handles: write the exact values again
            kp.foreach_set(k, s[k])
        tag_fc(fc)                                           # v2: no fc.update() here: it would re-align or re-type the restored handles


def _remove_fc(ob, fc):
    """Remove an f-curve we created (layered actions: from the channelbag; legacy: from the action)."""
    ad = ob.animation_data
    act = ad.action
    if hasattr(act, "layers"):
        for layer in act.layers:
            for strip in layer.strips:
                try:
                    cb = strip.channelbag(ad.action_slot)
                except Exception:   # slot without a channelbag: look at the next strip
                    cb = None
                if cb and fc in list(cb.fcurves):
                    cb.fcurves.remove(fc)
                    return
    else:
        act.fcurves.remove(fc)


def ensure_fcurve(ob, bone, prop, idx, like_frames, static_value):
    """existing f-curve or a new one that holds `static_value` at `like_frames` (so a channel that was not animated keeps its pose elsewhere)"""
    path = 'pose.bones["%s"].%s' % (bone, prop)
    fc = _find_fc(ob, path, idx)
    if fc:
        return fc, False
    if ob.animation_data is None:
        ob.animation_data_create()
    if ob.animation_data.action is None:
        ob.animation_data.action = bpy.data.actions.new(ob.name + "Action")
    fc = C.new_fcurve(ob, path, idx, bone)
    for f in like_frames:
        fc.keyframe_points.insert(f, static_value, options={'FAST'})
    fc.update()
    return fc, True


def set_key(fc, frame, value, breakdown=False, key_type=None):
    """set or insert one key. Returns 'set' | 'inserted'. A new key is a KEYFRAME unless breakdown / key_type says otherwise"""
    if breakdown and not key_type:
        key_type = 'BREAKDOWN'
    kp = fc.keyframe_points
    for k in kp:
        if abs(k.co[0] - frame) < 1e-3:
            d = value - k.co[1]
            k.co[1] = value
            k.handle_left[1] += d
            k.handle_right[1] += d
            safe_update(fc)
            return 'set'
    k = kp.insert(frame, value, options={'FAST'})
    k.type = key_type if key_type else 'KEYFRAME'
    safe_update(fc)
    return 'inserted'


def channels_of(basis, pb, ob, bone, frame, which, prev=None):
    """values to write for 'LOC' / 'ROT' -> {(prop, idx): value}. prev: {(prop, idx): value} the new rotation should stay close to
    (v2: the handle's own values when a handle is edited; default the key values)"""
    prev = prev or {}
    out = {}
    if 'LOC' in which:
        for i, v in enumerate(basis.to_translation()):
            out[(LOC, i)] = float(v)
    if 'ROT' in which:
        mode = pb.rotation_mode
        if mode == 'QUATERNION':
            q = basis.to_quaternion()
            pq = Quaternion([prev.get(("rotation_quaternion", i), _eval(ob, bone, "rotation_quaternion", i, frame, pb.rotation_quaternion[i])) for i in range(4)])
            if q.dot(pq) < 0:
                q.negate()
            for i in range(4):
                out[("rotation_quaternion", i)] = float(q[i])
        elif mode in ('XYZ', 'XZY', 'YXZ', 'YZX', 'ZXY', 'ZYX'):
            pe = Euler([prev.get(("rotation_euler", i), _eval(ob, bone, "rotation_euler", i, frame, pb.rotation_euler[i])) for i in range(3)], mode)
            e = basis.to_euler(mode, pe)
            for i in range(3):
                out[("rotation_euler", i)] = float(e[i])
        else:                                               # axis-angle: written as a quaternion's equivalent
            aa = basis.to_quaternion().to_axis_angle()
            out[("rotation_axis_angle", 0)] = float(aa[1])
            for i in range(3):
                out[("rotation_axis_angle", i + 1)] = float(aa[0][i])
    return out


def _basis_at(ob, frame):
    """REVIEW: the object's matrix_basis at `frame` from its own f-curves (deltas included), current values for channels without one"""
    def ch(prop, n):
        cur = getattr(ob, prop)
        return [(lambda fc: fc.evaluate(frame) if fc else cur[i])(_find_fc(ob, prop, i)) for i in range(n)]
    loc = Vector(ch("location", 3)) + ob.delta_location
    rm = ob.rotation_mode
    if rm == 'QUATERNION':
        R = Quaternion(ch("rotation_quaternion", 4)).normalized().to_matrix()
    elif rm == 'AXIS_ANGLE':
        aa = ch("rotation_axis_angle", 4)
        R = Quaternion(Vector(aa[1:]).normalized() if Vector(aa[1:]).length > 1e-9 else Vector((0, 1, 0)), aa[0]).to_matrix()
    else:
        R = Euler(ch("rotation_euler", 3), rm).to_matrix()
    R = ob.delta_rotation_euler.to_matrix() @ R if rm not in ('QUATERNION', 'AXIS_ANGLE') else ob.delta_rotation_quaternion.to_matrix() @ R
    sc = [a * b for a, b in zip(ch("scale", 3), ob.delta_scale)]
    return Matrix.LocRotScale(loc, R, Vector(sc))


def _eval(ob, bone, prop, idx, frame, default):
    fc = _find_fc(ob, 'pose.bones["%s"].%s' % (bone, prop), idx)
    return fc.evaluate(frame) if fc else default


# ---------------------------------------------------------------------------------------------------------------------
class DragSession:
    """one path-point drag. mode: 'LOC' (bone head / object), 'AIM' (bone tip: rotate about the head), 'TWO' (2-bone aim of the parent chain)."""

    def __init__(self, cache, spec, frame, rt_cfg, breakdown_ok=True, insert=False, key_type='BREAKDOWN'):
        """Snapshot the keys of the bone (or object) and take its pose at the key frame from the cache: M_orig, so the drag solves against the pose as
        it was, not as it changes while dragging."""
        self.cache, self.spec, self.frame = cache, spec, int(frame)
        self.cfg = rt_cfg
        self.insert_ok = bool(insert)          # v2: a plain drag of a frame dot no longer inserts a key; only an explicit insert does
        self.insert_type = key_type
        self.ob = bpy.data.objects[spec.owner]
        self.is_key = None
        self.new_key = False
        self.moved = False
        self.times = []
        self.created = []
        self.touched = set()
        self.mode = None
        self.last_error = None
        if spec.kind == 'BONE':
            a = cache.arms[spec.owner]
            self.a = a
            self.bi = a.bidx[spec.bone]
            keys = C.key_frames_of_bone(a, spec.bone)
            self.keys = keys
            self.is_key = any(abs(k - self.frame) < 1e-3 for k in keys)
            self.M_orig = a.mats[self.frame].copy()      # all bones at the key frame as they were when the drag began
            self.M0 = self.M_orig[self.bi].copy()
            self.head0 = self.M0[:3, 3].copy()
            self.tip0 = self.head0 + self.M0[:3, 1] * a.length[self.bi]
            self.p0 = self.head0 if spec.point == 'HEAD' else self.tip0
            self.snaps = {spec.bone: snapshot_bone(self.ob, spec.bone)}
        else:
            o = cache.objs[spec.owner]
            self.o = o
            self.keys = C.key_frames_of_object(o)
            self.is_key = any(abs(k - self.frame) < 1e-3 for k in self.keys)
            self.M0 = o.mats[self.frame].copy()
            self.p0 = self.M0[:3, 3].copy()
            self.snaps = {None: {(fc.data_path, fc.array_index): fcurve_snapshot(fc) for fc in C.iter_fcurves(self.ob)}}
        self.prev_key = max([k for k in self.keys if k < self.frame - 1e-3], default=self.cache.window[0])
        self.next_key = min([k for k in self.keys if k > self.frame + 1e-3], default=self.cache.window[1])
        if not self.keys:
            self.prev_key, self.next_key = self.cache.window
        self.use_two_bone = False

    # -- mode
    def choose_mode(self, two_bone=False):
        """LOC (head of a free bone, an object), AIM (tip: rotate the bone about its head so the tip points at the target), TWO (2-bone aim), NONE (the
        head of a connected bone: it follows its parent)."""
        if self.spec.kind == 'OBJ':
            return 'LOC'
        bone = self.ob.data.bones[self.spec.bone]
        if self.spec.point == 'HEAD':
            return 'LOC' if not bone.use_connect else 'NONE'
        if two_bone and bone.parent and bone.parent.parent:
            return 'TWO'
        return 'AIM'

    def movable(self):
        return self.choose_mode() != 'NONE'

    # REVIEW: refuse before any write when the keys could not move the point (locks, constraints, IK, drivers, bone/vertex parents);
    # the drag wrote silent dead keys there (0 mm moved under IK / Copy Rotation, locked channels written, objects off by metres).
    def refusal(self, two_bone=False):
        """-> None, or a short reason why this point cannot be dragged"""
        mode = self.choose_mode(two_bone)
        ob = self.ob
        why = data_refusal(ob)                               # REVIEW2: linked action / NLA tweak mode
        if why:
            return why
        drivers = {d.data_path for d in (ob.animation_data.drivers if ob.animation_data else ())}
        if self.spec.kind == 'OBJ':
            if ob.parent and ob.parent_type not in ('OBJECT', 'ARMATURE'):
                return "%s hangs on a %s: drag its parent instead" % (ob.name, ob.parent_type.lower())
            for c in ob.constraints:
                if _active_con(c) and c.type not in _ROT_ONLY:
                    return "%s has the constraint '%s': the key would be overridden" % (ob.name, c.name)
            if "location" in drivers:
                return "%s location is driven" % ob.name
            return None
        if mode == 'NONE':
            return None
        names = [self.spec.bone] if mode != 'TWO' else [self.ob.data.bones[self.spec.bone].parent.name, self.ob.data.bones[self.spec.bone].parent.parent.name]
        which = 'LOC' if mode == 'LOC' else 'ROT'
        ik_chain = set()
        for p in ob.pose.bones:
            for c in p.constraints:
                if c.type == 'IK' and _active_con(c):
                    b, k = p.bone, 0
                    while b is not None and (c.chain_count == 0 or k < c.chain_count):
                        ik_chain.add(b.name); b = b.parent; k += 1
        for n in names:
            pb = ob.pose.bones[n]
            if n in ik_chain:
                return "%s is moved by IK: drag the IK control instead" % n
            for c in pb.constraints:
                if _active_con(c) and c.type not in (_ROT_ONLY if which == 'LOC' else _LOC_ONLY):
                    return "%s has the constraint '%s': the key would be overridden" % (n, c.name)
            if which == 'LOC':
                if any(pb.lock_location):
                    return "%s has locked location channels" % n
                prop = "location"
            else:
                rm = pb.rotation_mode
                prop = "rotation_quaternion" if rm == 'QUATERNION' else ("rotation_axis_angle" if rm == 'AXIS_ANGLE' else "rotation_euler")
                if any(pb.lock_rotation) or (rm in ('QUATERNION', 'AXIS_ANGLE') and pb.lock_rotations_4d and pb.lock_rotation_w):
                    return "%s has locked rotation channels" % n
            if 'pose.bones["%s"].%s' % (n, prop) in drivers:
                return "%s %s is driven" % (n, prop.replace("_", " "))
        return None

    # -- apply
    def update(self, target_world, two_bone=False, budget=0.012, fill=True):
        """move the path point (at self.frame) to target_world (3 floats): edit the keys, dirty the span, refill nearest frames within budget"""
        t0 = time.perf_counter()
        self.mode = self.choose_mode(two_bone)
        T = np.asarray(target_world, np.float32)
        edits = {}
        if self.spec.kind == 'OBJ':
            Mn = self.M0.copy()
            Mn[:3, 3] += T - self.p0
            self._write_object(Mn)
        elif self.mode == 'NONE':
            return None
        elif self.mode == 'LOC':
            Mn = self.M0.copy()
            Mn[:3, 3] += T - self.p0
            self._write_bone(self.spec.bone, Mn, 'LOC')
        elif self.mode == 'AIM':
            old = self.tip0 - self.head0
            new = T - self.head0
            if np.linalg.norm(new) < 1e-9:
                return None
            Mn = aim_rotation(self.M0, old, new)
            self._write_bone(self.spec.bone, Mn, 'ROT')
        elif self.mode == 'TWO':
            L = self.ob.data.bones[self.spec.bone].parent
            U = L.parent
            li, ui = self.a.bidx[L.name], self.a.bidx[U.name]
            ML0 = self.M_orig[li]
            MU0 = self.M_orig[ui]
            # the effector (the dragged point) is rigid with the lower bone: it moves with the lower bone, bone X follows unchanged
            MU2, ML2, ok = solve_two_bone(MU0, ML0, self.p0, T)
            W = self.a.wmat[self.frame]
            Winv = np.linalg.inv(W)
            self._write_bone(U.name, np.array(MU2, np.float32), 'ROT')
            P_arm = _M(Winv @ np.array(MU2, np.float32))
            self._write_bone(L.name, np.array(ML2, np.float32), 'ROT', parent_arm=P_arm)
        self.moved = True
        t1 = time.perf_counter()
        self._after_write()
        if fill:
            span = self._span_frames()
            self.cache.fill_slice(budget, playhead=self.frame, only_frames=span)
        self.times.append((t1 - t0, time.perf_counter() - t1))
        return self.mode

    def _span_frames(self):
        lo, hi = int(np.floor(self.prev_key)), int(np.ceil(self.next_key))
        w0, w1 = self.cache.window
        return list(range(max(lo, w0), min(hi, w1) + 1))

    def _after_write(self):
        """Tell the cache what changed: the dragged bone's dependents are dirty between the neighbouring keys, and the snapshot is taken again so the
        next scan does not report our own edit as an outside change."""
        c = self.cache
        lo, hi = self.prev_key, self.next_key
        if self.spec.kind == 'BONE':
            for b in self.touched:
                c.invalidate_frames(self.spec.owner, b, lo, hi)
            ac = c.arms[self.spec.owner]
            ac.scan, ac.sig = C.scan_object(self.ob)
            ac.static = C.static_snapshot(self.ob, ac.scan, True)
        else:
            o = c.objs[self.spec.owner]
            for f in o.valid:
                if lo <= f <= hi:
                    o.valid[f] = False
            o.scan, o.sig = C.scan_object(self.ob)
            o.static = C.static_snapshot(self.ob, o.scan, False)

    def _write_bone(self, bone, M_world, which, parent_arm=None):
        """Write only the channels of that bone (existing f-curves edited, handles shifted with the value; a missing channel is created holding
        its old value on the sibling keys so other frames keep their pose)."""
        pb = self.ob.pose.bones[bone]
        if bone not in self.snaps:
            self.snaps[bone] = snapshot_bone(self.ob, bone)
        basis = bone_basis(self.ob, self.a, bone, self.frame, M_world, parent_arm, getattr(self, 'M_orig', None))
        vals = channels_of(basis, pb, self.ob, bone, self.frame, which)
        keyed_frames = C.key_frames_of_bone(self.a, bone)
        make_bd = (not self.is_key) and bool(self.cfg_breakdown())
        kt = self.insert_type if make_bd else None
        if not self.is_key and not self.cfg_breakdown():
            return
        for (prop, idx), v in vals.items():
            exist = _find_fc(self.ob, 'pose.bones["%s"].%s' % (bone, prop), idx)
            if exist is None:
                static = getattr(pb, prop)[idx] if prop != "rotation_axis_angle" else pb.rotation_axis_angle[idx]
                fc, new = ensure_fcurve(self.ob, bone, prop, idx, keyed_frames or [self.frame], static)
                if new:
                    self.created.append(fc)
            else:
                fc = exist
            res = set_key(fc, self.frame, v, breakdown=make_bd, key_type=kt)
            if res == 'inserted':
                self.new_key = True
        self.touched.add(bone)
        if bone not in self.snaps:
            pass

    def _write_object(self, M_world):
        """Object key: the parent as it is at the KEY frame (not the playhead), so an animated parent does not put the key metres off."""
        ob = self.ob
        if not hasattr(self, "_P_eff"):
            # REVIEW: the parent as it is at the KEY frame, not at the playhead (an animated parent put the key metres off):
            # P_eff = cached world(f) @ basis(f)^-1, basis from the object's own f-curves at f (current values where unanimated).
            self._P_eff = (_M(self.M0) @ _basis_at(ob, self.frame).inverted()) if ob.parent else Matrix.Identity(4)
            if ob.parent and any(_active_con(c) for c in ob.constraints) and self.cache.ev.method == 'HIDDEN':
                # a rotation-only constraint (Track To camera) changes the cached rotation: read the parent itself at f instead
                self.cache.ev.begin(self.cache.tracked_objects())
                dg = self.cache.ev.depsgraph_at(self.frame)
                self._P_eff = ob.parent.evaluated_get(dg).matrix_world @ ob.matrix_parent_inverse
        local = self._P_eff.inverted() @ _M(M_world)
        if not self.is_key and not self.cfg_breakdown():
            return
        # v2: the delta location is part of the basis in both cases (v1 subtracted it only with a parent)
        for i, v in enumerate(local.to_translation() - ob.delta_location):
            fc = _find_fc(ob, "location", i)
            if fc is None:
                if ob.animation_data is None:
                    ob.animation_data_create()
                if ob.animation_data.action is None:
                    ob.animation_data.action = bpy.data.actions.new(ob.name + "Action")
                fc = C.new_fcurve(ob, "location", i, "Object Transforms")
                for f in (self.keys or [self.frame]):
                    fc.keyframe_points.insert(f, ob.location[i], options={'FAST'})
                self.created.append(fc)
            if set_key(fc, self.frame, float(v), breakdown=not self.is_key, key_type=self.insert_type) == 'inserted':
                self.new_key = True
        self.touched.add(None)

    def cfg_breakdown(self):
        return self.insert_ok

    # -- end
    def _restore_all(self):
        """Exact undo of everything this session wrote (cancel and the slip / spacing re-apply)."""
        if self.spec.kind == 'BONE':
            for b in list(self.touched):
                restore_bone(self.ob, b, self.snaps.get(b) or {}, self.created)
        else:
            for fc in list(C.iter_fcurves(self.ob)):
                key = (fc.data_path, fc.array_index)
                s = self.snaps[None].get(key)
                if s is None:
                    _remove_fc(self.ob, fc)
                    continue
                kp = fc.keyframe_points
                n = len(s["types"])
                while len(kp) > n:
                    kp.remove(kp[len(kp) - 1])
                if len(kp) < n:
                    kp.add(n - len(kp))
                for k in ("co", "handle_left", "handle_right"):
                    kp.foreach_set(k, s[k])
                for kk, (hl, hr, ip, ty) in zip(kp, s["types"]):
                    kk.handle_left_type, kk.handle_right_type, kk.interpolation, kk.type = hl, hr, ip, ty
                for k in ("co", "handle_left", "handle_right"):
                    kp.foreach_set(k, s[k])
                tag_fc(fc)

    def cancel(self):
        self._restore_all()
        self._after_write()
        self.cache.fill_slice(0.05, playhead=self.frame, only_frames=self._span_frames())
        self.moved = False

    def retime_to(self, new_frame, budget=0.012):
        """Shift-drag: slide the key from its original frame to new_frame (a 'Timing' edit). Values stay, neighbours bound it."""
        new_frame = int(new_frame)
        self._restore_all()
        if self.spec.kind == 'BONE':
            self.touched = {self.spec.bone}
            self.last_retimed = retime_key(self.ob, self.spec.bone, self.frame, new_frame)
        else:
            self.touched = {None}
            self.last_retimed = retime_key(self.ob, None, self.frame, new_frame)
        self.cur_frame = new_frame
        self.moved = True
        self._after_write()
        self.cache.fill_slice(budget, playhead=new_frame, only_frames=self._span_frames())


def prepare_bones(session, extra_bones):
    """snapshot more bones before the first write (2-bone mode touches the parents too)"""
    for b in extra_bones:
        if b not in session.snaps:
            session.snaps[b] = snapshot_bone(session.ob, b)


# ---------------------------------------------------------------------------------------------------------------------
def retime_key(ob, bone, f_from, f_to):
    """v2: slip the key at f_from (all channels of `bone`, or all of the object's) to f_to, keeping VALUES and SHAPE.
    Values never change. The time offsets of the key's two handles and of the facing handles of the two neighbouring keys are scaled by
    the new segment lengths over the old ones: that is a linear time warp of each segment, so the spatial path stays where it is and only
    the frame dots slide along it. The key and its two neighbours get Free handles (so Blender does not recalculate them later).
    Returns the number of channels changed (0: the new frame is not strictly between the neighbours)."""
    n = 0
    fcs = bone_fcurves(ob, bone) if bone else list(C.iter_fcurves(ob))
    for fc in fcs:
        kp = fc.keyframe_points
        idx = next((i for i, k in enumerate(kp) if abs(k.co[0] - f_from) < 1e-3), None)
        if idx is None:
            continue
        k = kp[idx]
        p = kp[idx - 1] if idx > 0 else None
        q = kp[idx + 1] if idx + 1 < len(kp) else None
        t_k = k.co[0]
        if (p is not None and f_to <= p.co[0] + 1e-3) or (q is not None and f_to >= q.co[0] - 1e-3):
            continue
        s0 = (f_to - p.co[0]) / (t_k - p.co[0]) if p is not None else None
        s1 = (q.co[0] - f_to) / (q.co[0] - t_k) if q is not None else None
        for kk in (p, k, q):
            if kk is not None:
                kk.handle_left_type, kk.handle_right_type = 'FREE', 'FREE'
        hl_off, hr_off = t_k - k.handle_left[0], k.handle_right[0] - t_k
        p_off = (p.handle_right[0] - p.co[0]) if p is not None else 0.0
        q_off = (q.co[0] - q.handle_left[0]) if q is not None else 0.0
        k.co[0] = f_to
        k.handle_left[0] = f_to - hl_off * (s0 if s0 is not None else 1.0)
        k.handle_right[0] = f_to + hr_off * (s1 if s1 is not None else 1.0)
        if p is not None:
            p.handle_right[0] = p.co[0] + p_off * s0
        if q is not None:
            q.handle_left[0] = q.co[0] - q_off * s1
        n += 1
    return n
