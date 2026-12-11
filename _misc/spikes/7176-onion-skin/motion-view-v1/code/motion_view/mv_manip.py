"""Motion View: moving a path point = editing the pose at that key (Part 3, the theory to test). No gpu, no events here:
DragSession is driven by the modal operator (mv_ops) and by the tests alike."""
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


def _M(a):
    return Matrix([list(map(float, r)) for r in np.asarray(a)])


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
        fc.update()


def _remove_fc(ob, fc):
    ad = ob.animation_data
    act = ad.action
    if hasattr(act, "layers"):
        for layer in act.layers:
            for strip in layer.strips:
                try:
                    cb = strip.channelbag(ad.action_slot)
                except Exception:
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


def set_key(fc, frame, value, breakdown=False):
    """set or insert one key. Returns 'set' | 'inserted'"""
    kp = fc.keyframe_points
    for k in kp:
        if abs(k.co[0] - frame) < 1e-3:
            d = value - k.co[1]
            k.co[1] = value
            k.handle_left[1] += d
            k.handle_right[1] += d
            fc.update()
            return 'set'
    k = kp.insert(frame, value, options={'FAST'})
    if breakdown:
        k.type = 'BREAKDOWN'
    fc.update()
    return 'inserted'


def channels_of(basis, pb, ob, bone, frame, which):
    """values to write for 'LOC' / 'ROT' -> {(prop, idx): value}"""
    out = {}
    if 'LOC' in which:
        for i, v in enumerate(basis.to_translation()):
            out[(LOC, i)] = float(v)
    if 'ROT' in which:
        mode = pb.rotation_mode
        if mode == 'QUATERNION':
            q = basis.to_quaternion()
            prev = Quaternion([_eval(ob, bone, "rotation_quaternion", i, frame, pb.rotation_quaternion[i]) for i in range(4)])
            if q.dot(prev) < 0:
                q.negate()
            for i in range(4):
                out[("rotation_quaternion", i)] = float(q[i])
        elif mode in ('XYZ', 'XZY', 'YXZ', 'YZX', 'ZXY', 'ZYX'):
            prev = Euler([_eval(ob, bone, "rotation_euler", i, frame, pb.rotation_euler[i]) for i in range(3)], mode)
            e = basis.to_euler(mode, prev)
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

    def __init__(self, cache, spec, frame, rt_cfg, breakdown_ok=True):
        self.cache, self.spec, self.frame = cache, spec, int(frame)
        self.cfg = rt_cfg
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
        pb = self.ob.pose.bones[bone]
        if bone not in self.snaps:
            self.snaps[bone] = snapshot_bone(self.ob, bone)
        basis = bone_basis(self.ob, self.a, bone, self.frame, M_world, parent_arm, getattr(self, 'M_orig', None))
        vals = channels_of(basis, pb, self.ob, bone, self.frame, which)
        keyed_frames = C.key_frames_of_bone(self.a, bone)
        make_bd = (not self.is_key) and bool(self.cfg_breakdown())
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
            res = set_key(fc, self.frame, v, breakdown=make_bd)
            if res == 'inserted':
                self.new_key = True
        self.touched.add(bone)
        if bone not in self.snaps:
            pass

    def _write_object(self, M_world):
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
        for i, v in enumerate(local.to_translation() - (ob.delta_location if ob.parent else Vector())):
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
            if set_key(fc, self.frame, float(v), breakdown=not self.is_key) == 'inserted':
                self.new_key = True
        self.touched.add(None)

    def cfg_breakdown(self):
        return getattr(self.cfg, "breakdown_insert", True)

    # -- end
    def _restore_all(self):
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
                fc.update()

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
            retime_key(self.ob, self.spec.bone, self.frame, new_frame)
        else:
            self.touched = {None}
            retime_key(self.ob, None, self.frame, new_frame)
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
    """slide the key at f_from (all channels of `bone`, or the object's) to f_to. The values stay; only time changes."""
    n = 0
    fcs = bone_fcurves(ob, bone) if bone else list(C.iter_fcurves(ob))
    for fc in fcs:
        for k in fc.keyframe_points:
            if abs(k.co[0] - f_from) < 1e-3:
                d = f_to - k.co[0]
                k.co[0] += d
                k.handle_left[0] += d
                k.handle_right[0] += d
                n += 1
        fc.update()
    return n
