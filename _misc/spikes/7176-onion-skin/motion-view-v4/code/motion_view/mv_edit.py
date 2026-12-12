"""Motion View v2: the edit core. No events, no gpu. Driven by the gizmo, the tool operator and the tests alike.

Principle: ARC AND TIMING ARE SEPARATE EDITS. A Bezier segment of an f-curve has, per channel, value control points (key value, handle
values) and time control points (key time, handle times). The SHAPE of a path in space depends only on the VALUES, the TIMING only on
the TIMES:
  arc edits    write values only  (co[1], handle_left[1], handle_right[1])      KEY_MOVE, KEY_SLIDE_PATH, HANDLE_MOVE
  timing edits write times only   (co[0], handle_left[0], handle_right[0])      KEY_SLIP_TIME, SPACING_SLIP
and a timing edit leaves the spatial path where it is (the frame dots slide along it). The tests assert exactly this, field by field.
Why it matters: an animator wants to move the pose without touching the timing and slip the timing without losing the arc.

Contents: the pure maths (Bezier time solve, spacing solve, polyline nearest point), HandleModel (where a tangent handle is in 3D),
selection (kept in the runtime, mirrored to the f-curve keys and back), pick() (the one hit test), EditSession (one gesture, five kinds,
begin = constructor, update, cancel, finish), and the key operations of the menu (handle type, insert, delete).
Why no events here: the gizmo, the operator and the tests drive the same code with plain numbers, so every route writes the same f-curves.

Native mapping: the transform system. KEY_MOVE / HANDLE_MOVE are transform modes on keyframe handles with proportional editing and
snapping; the slip and slide edits are new transform modes (time scaling of a segment's handles); selection is the keyframe selection
flags (no mirroring needed); pick() is the gizmo / overlay select buffer; HandleModel is a function in the motion path code; the
fc.update() workarounds go away because C++ calls BKE_fcurve_handles_recalc with the intended flags.
"""
import math
import time
import numpy as np
import bpy
from mathutils import Matrix, Vector, Quaternion, Euler
from . import mv_cache as C
from . import mv_manip as M
from . import mv_paths as P
from . import mv_theme as TH
from . import mv_log as LOG                                   # REVIEW4: selection changes go to the event log

KEY_MOVE, KEY_SLIP_TIME, KEY_SLIDE_PATH, HANDLE_MOVE, SPACING_SLIP = 'KEY_MOVE', 'KEY_SLIP_TIME', 'KEY_SLIDE_PATH', 'HANDLE_MOVE', 'SPACING_SLIP'
KEY, HANDLE_L, HANDLE_R, FRAME = 'KEY', 'HANDLE_L', 'HANDLE_R', 'FRAME'
KEY_RADIUS, HANDLE_RADIUS, FRAME_RADIUS = 14.0, 10.0, 9.0      # px at UI scale 1
KEY_BONUS, HANDLE_BONUS = 2.0, 1.0                              # a key wins over a plain frame dot only when it is closer by more than this (v1: 4)


# ---------------------------------------------------------------------------------------------------------------------
# pure maths (small, testable)
def bez(p0, p1, p2, p3, u):
    w = 1.0 - u
    return w * w * w * p0 + 3.0 * w * w * u * p1 + 3.0 * w * u * u * p2 + u * u * u * p3


def time_at(t0, t1, a, b, u):
    """time of the Bezier parameter u of a segment from t0 to t1 whose out-handle is at t0+a and in-handle at t1-b"""
    return bez(t0, t0 + a, t1 - b, t1, u)


def solve_u(t0, t1, a, b, f, iters=70):
    """the Bezier parameter u in [0,1] with time(u) == f (the time curve is monotonic while a + b <= t1 - t0)"""
    if f <= t0:
        return 0.0
    if f >= t1:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        if time_at(t0, t1, a, b, mid) < f:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def correct_handles(t0, v0, hr, t1, v1, hl):
    """what Blender does before evaluating a segment: if the two handles together are longer (in time) than the segment, both are
    scaled down (time AND value). hr = (t, v) of the out handle of the first key, hl = (t, v) of the in handle of the second."""
    h1 = (t0 - hr[0], v0 - hr[1])
    h2 = (t1 - hl[0], v1 - hl[1])
    L = t1 - t0
    l1, l2 = abs(h1[0]), abs(h2[0])
    if l1 + l2 == 0.0:
        return hr, hl
    if l1 + l2 > L:
        fac = L / (l1 + l2)
        return (t0 - fac * h1[0], v0 - fac * h1[1]), (t1 - fac * h2[0], v1 - fac * h2[1])
    return hr, hl


def eval_snapshot(snap, frame):
    """value of a snapshot of an f-curve (v1 fcurve_snapshot: co / handle_left / handle_right / types) at `frame`: constant extrapolation,
    Bezier, Linear and Constant segments (other easing types are read as Linear). Used for 'slide along the path': the ORIGINAL curves."""
    co = snap["co"].reshape(-1, 2).astype(np.float64)
    n = len(co)
    if n == 0:
        return None
    if frame <= co[0, 0]:
        return float(co[0, 1])
    if frame >= co[-1, 0]:
        return float(co[-1, 1])
    i = int(np.searchsorted(co[:, 0], frame, side='right')) - 1
    t0, v0, t1, v1 = co[i, 0], co[i, 1], co[i + 1, 0], co[i + 1, 1]
    interp = snap["types"][i][2]
    if interp == 'CONSTANT':
        return float(v0)
    if interp != 'BEZIER':
        return float(v0 + (v1 - v0) * (frame - t0) / (t1 - t0))
    hr = snap["handle_right"].reshape(-1, 2).astype(np.float64)[i]
    hl = snap["handle_left"].reshape(-1, 2).astype(np.float64)[i + 1]
    hr, hl = correct_handles(t0, v0, tuple(hr), t1, v1, tuple(hl))
    u = solve_u(t0, t1, hr[0] - t0, t1 - hl[0], frame)
    return float(bez(v0, hr[1], hl[1], v1, u))


def spacing_solve(t0, t1, a0, b0, u_star, f_target):
    """new handle time lengths (a, b) with ONE parameter g: a = a0 e^g, b = b0 e^-g, such that the new time curve gives
    time(u_star) == f_target. time(u_star) grows with g (monotonic), so bisection. a and b stay >= eps and a + b stays <= t1 - t0
    (above that Blender scales both handles, which would bend the path). Returns (a, b, g, clamped).
    Why one parameter: two free lengths would allow many solutions; scaling a up and b down by the same factor is the natural "push the
    spacing toward one key" gesture and keeps the solution unique. Why the feasible interval is scanned first: a0 e^g + b0 e^-g is convex in g,
    so the allowed g form one interval around the start; inside it bisection is safe. Outside the reachable range the result is clamped
    to the limit (clamped = True) and the dragged dot stops there."""
    L = t1 - t0
    eps = max(1e-3, 1e-4 * L)
    a0, b0 = max(a0, eps), max(b0, eps)
    gs = np.arange(-8.0, 8.0001, 0.02)
    aa, bb = a0 * np.exp(gs), b0 * np.exp(-gs)
    ok = (aa >= eps) & (bb >= eps) & (aa + bb <= L * (1.0 - 1e-9))
    if not ok.any():
        return a0, b0, 0.0, True
    i0 = int(np.argmin(np.abs(gs)))
    if not ok[i0]:
        i0 = int(np.nonzero(ok)[0][np.argmin(np.abs(gs[ok]))])
    lo_i = i0
    while lo_i > 0 and ok[lo_i - 1]:
        lo_i -= 1
    hi_i = i0
    while hi_i + 1 < len(gs) and ok[hi_i + 1]:
        hi_i += 1
    g_lo, g_hi = float(gs[lo_i]), float(gs[hi_i])

    def tt(g):
        return time_at(t0, t1, a0 * math.exp(g), b0 * math.exp(-g), u_star)
    clamped = False
    if f_target <= tt(g_lo):
        g, clamped = g_lo, True
    elif f_target >= tt(g_hi):
        g, clamped = g_hi, True
    else:
        lo, hi = g_lo, g_hi
        for _ in range(60):
            mid = 0.5 * (lo + hi)
            if tt(mid) < f_target:
                lo = mid
            else:
                hi = mid
        g = 0.5 * (lo + hi)
    return a0 * math.exp(g), b0 * math.exp(-g), g, clamped


def nearest_on_polyline(xy, frames, have, mouse, lo=None, hi=None):
    """nearest point of the screen polyline through consecutive samples -> (fractional frame, distance px) or (None, inf).
    Only segments whose two samples exist and whose frames lie in [lo, hi]."""
    xy = np.asarray(xy, np.float64)
    fr = np.asarray(frames, np.float64)
    ok = np.asarray(have, bool)[:-1] & np.asarray(have, bool)[1:]
    if lo is not None:
        ok &= fr[:-1] >= lo - 1e-9
    if hi is not None:
        ok &= fr[1:] <= hi + 1e-9
    if not ok.any():
        return None, float("inf")
    A, B = xy[:-1], xy[1:]
    AB = B - A
    den = np.maximum((AB * AB).sum(1), 1e-12)
    t = np.clip(((np.asarray(mouse, np.float64)[None] - A) * AB).sum(1) / den, 0.0, 1.0)
    d = np.linalg.norm(A + AB * t[:, None] - np.asarray(mouse, np.float64)[None], axis=1)
    d[~ok] = float("inf")
    i = int(np.argmin(d))
    return float(fr[i] + t[i] * (fr[i + 1] - fr[i])), float(d[i])


def project_to_region(rv3d, w, h, p):
    pm = np.array(rv3d.perspective_matrix, np.float64)
    p = np.asarray(p, np.float64).reshape(-1, 3)
    q = np.concatenate([p, np.ones((len(p), 1))], 1) @ pm.T
    ww = np.where(np.abs(q[:, 3]) < 1e-9, 1e-9, q[:, 3])
    return np.stack([(q[:, 0] / ww * 0.5 + 0.5) * w, (q[:, 1] / ww * 0.5 + 0.5) * h], 1), q[:, 3] > 0


def mouse_ray(rv3d, w, h, mxy):
    """(origin, direction, view direction) of the mouse ray from the perspective matrix alone (works for stand-in views too)"""
    pm = np.array(rv3d.perspective_matrix, np.float64)
    inv = np.linalg.inv(pm)
    nx, ny = mxy[0] / max(w, 1) * 2.0 - 1.0, mxy[1] / max(h, 1) * 2.0 - 1.0

    def unp(z):
        q = inv @ np.array([nx, ny, z, 1.0])
        return q[:3] / q[3]
    near, far = unp(-1.0), unp(1.0)
    d = far - near
    d /= max(np.linalg.norm(d), 1e-12)
    c0, c1 = inv @ np.array([0, 0, -1.0, 1.0]), inv @ np.array([0, 0, 1.0, 1.0])
    vd = c1[:3] / c1[3] - c0[:3] / c0[3]
    vd /= max(np.linalg.norm(vd), 1e-12)
    return near, d, vd


# ---------------------------------------------------------------------------------------------------------------------
# channels
class Chan:
    __slots__ = ("bone", "prop", "idx", "fc")

    def __init__(self, bone, prop, idx, fc):
        self.bone, self.prop, self.idx, self.fc = bone, prop, idx, fc


def rot_prop(pb):
    m = pb.rotation_mode
    return ("rotation_quaternion", 4) if m == 'QUATERNION' else (("rotation_axis_angle", 4) if m == 'AXIS_ANGLE' else ("rotation_euler", 3))


def fc_map(ob, bone):
    """{(prop, idx): f-curve} of one bone (or of the object itself with bone=None)"""
    out = {}
    for fc in C.iter_fcurves(ob):
        if bone is None:
            if '"' not in fc.data_path and "." not in fc.data_path:
                out[(fc.data_path, fc.array_index)] = fc
        elif C.bone_of_path(fc.data_path) == bone:
            out[(fc.data_path.rsplit(".", 1)[-1], fc.array_index)] = fc
    return out


def point_mode(spec, ob):
    """which channels drive the path point: 'LOC' (object, bone head), 'AIM' (bone tip), None (head of a connected bone)"""
    if spec.kind == 'OBJ':
        return 'LOC'
    if spec.point == 'HEAD':
        return None if ob.data.bones[spec.bone].use_connect else 'LOC'
    return 'AIM'


def driving_channels(ob, spec, mode=None):
    """The f-curves that drive the path point: location for an object or a bone head, the rotation channels of the bone for a tip. A head of a
    connected bone has none (it follows its parent). These are the only channels an arc edit of that path may touch."""
    mode = mode or point_mode(spec, ob)
    if mode is None:
        return []
    bone = spec.bone if spec.kind == 'BONE' else None
    fm = fc_map(ob, bone)
    if mode == 'LOC':
        props = [("location", 3)]
    else:
        props = [rot_prop(ob.pose.bones[bone])]
    return [Chan(bone, p, i, fm[(p, i)]) for p, n in props for i in range(n) if (p, i) in fm]


def key_index(fc, frame, tol=1e-3):
    for i, k in enumerate(fc.keyframe_points):
        if abs(k.co[0] - frame) < tol:
            return i
    return None


def keyed(chans, frame):
    """[(chan, key index)] of the channels that have a key at `frame`"""
    out = []
    for ch in chans:
        i = key_index(ch.fc, frame)
        if i is not None:
            out.append((ch, i))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# the forward map: channel values -> a point in space
def pose_values(pb, fm, frame, override=None):
    """all local channel values of a pose bone at `frame`: the f-curve value there (the pose value where not animated), with overrides"""
    ov = override or {}
    out = {}
    rp, rn = rot_prop(pb)
    for prop, n in (("location", 3), (rp, rn), ("scale", 3)):
        cur = getattr(pb, prop)
        for i in range(n):
            key = (prop, i)
            if key in ov:
                out[key] = float(ov[key])
            else:
                fc = fm.get(key)
                out[key] = float(fc.evaluate(frame)) if fc is not None else float(cur[i])
    return out


def basis_from_values(pb, vals):
    """matrix_basis from channel values (rotation by the bone's mode, quaternions normalised as Blender does). The forward half of M.bone_basis."""
    loc = Vector([vals[("location", i)] for i in range(3)])
    sc = Vector([vals[("scale", i)] for i in range(3)])
    rp, _ = rot_prop(pb)
    if pb.rotation_mode == 'QUATERNION':
        q = Quaternion([vals[(rp, i)] for i in range(4)])
        q = q.normalized() if q.magnitude > 1e-12 else Quaternion()
        rot = q
    elif pb.rotation_mode == 'AXIS_ANGLE':
        ax = Vector([vals[(rp, i)] for i in (1, 2, 3)])
        ax = ax.normalized() if ax.length > 1e-9 else Vector((0, 1, 0))
        rot = Quaternion(ax, vals[(rp, 0)])
    else:
        rot = Euler([vals[(rp, i)] for i in range(3)], pb.rotation_mode)
    return Matrix.LocRotScale(loc, rot, sc)


def pose_world(ob, a, bone, frame, basis, base_mats=None):
    """the inverse of M.bone_basis: world matrix of a bone for a local basis, parent pose of that frame from the cache"""
    b = ob.data.bones[bone]
    W = a.wmat[frame]
    Winv = np.linalg.inv(W)
    if b.parent:
        mats = a.mats[frame] if base_mats is None else base_mats
        Pm = M._M(Winv @ mats[a.bidx[b.parent.name]])
        pose = b.convert_local_to_pose(basis, b.matrix_local, parent_matrix=Pm, parent_matrix_local=b.parent.matrix_local)
    else:
        pose = b.convert_local_to_pose(basis, b.matrix_local)
    return M._M(W) @ pose


def obj_parent_eff(cache, ob, frame, M0):
    """world matrix of the parent part of an object at the KEY frame (identity without a parent): P_eff = world(f) @ basis(f)^-1"""
    if not ob.parent:
        return Matrix.Identity(4)
    return M._M(M0) @ M._basis_at(ob, frame).inverted()


def handle_values(k, side):
    return k.handle_left[1] if side == 'L' else k.handle_right[1]


class HandleModel:
    """where the two tangent handles of the key at `frame` are in 3D, and the numbers needed to drag them.
    Handle point = the path point computed with the driving channels set to their HANDLE values instead of their key values (the parent
    taken at the key frame from the cache). For a location path that is exactly the Bezier control polygon; for a tip path the tip of the bone
    with the rotation channels at the handle values. The difference to the key point is taken in the forward model and added to the
    cached key point, so a handle at the key value lands exactly on the key."""

    def __init__(self, cache, spec, frame, base_mats=None):
        self.ok = False
        self.spec, self.frame = spec, int(frame)
        ob = bpy.data.objects.get(spec.owner)
        if ob is None:
            return
        self.ob = ob
        self.mode = point_mode(spec, ob)
        if self.mode is None:
            return
        self.chans = driving_channels(ob, spec, self.mode)
        self.kc = keyed(self.chans, self.frame)
        if not self.kc:
            return
        k0 = self.kc[0][0].fc.keyframe_points[self.kc[0][1]]
        self.types = (k0.handle_left_type, k0.handle_right_type)
        f = self.frame
        if spec.kind == 'BONE':
            a = cache.arms.get(spec.owner)
            if a is None or f not in a.mats or f not in a.wmat:
                return
            self.a = a
            self.bi = a.bidx[spec.bone]
            self.pb = ob.pose.bones[spec.bone]
            self.fm = fc_map(ob, spec.bone)
            self.base_mats = base_mats if base_mats is not None else a.mats[f]
            m = a.mats[f][self.bi]
            self.key_cached = (m[:3, 3] if spec.point == 'HEAD' else m[:3, 3] + m[:3, 1] * a.length[self.bi]).astype(np.float64)
            self.vals_key = pose_values(self.pb, self.fm, f)
            self.fwd_key = self._point(self.vals_key)
        else:
            o = cache.objs.get(spec.owner)
            if o is None or f not in o.mats:
                return
            self.o = o
            self.M0 = o.mats[f]
            self.key_cached = np.asarray(self.M0[:3, 3], np.float64)
            self.P_eff = obj_parent_eff(cache, ob, f, self.M0)
            self.vals_key = {("location", i): float(self.kc_value(i)) for i in range(3)}
            self.fwd_key = np.zeros(3)
        self.ok = True

    def kc_value(self, i):
        for ch, ki in self.kc:
            if ch.idx == i:
                return ch.fc.keyframe_points[ki].co[1]
        fc = fc_map(self.ob, None).get(("location", i))
        return fc.evaluate(self.frame) if fc is not None else self.ob.location[i]

    def override(self, side):
        return {(ch.prop, ch.idx): handle_values(ch.fc.keyframe_points[ki], side) for ch, ki in self.kc}

    def world_matrix(self, vals):
        return pose_world(self.ob, self.a, self.spec.bone, self.frame, basis_from_values(self.pb, vals), self.base_mats)

    def _point(self, vals):
        Mw = self.world_matrix(vals)
        if self.spec.point == 'HEAD':
            return np.array(Mw.translation, np.float64)
        return np.array(Mw.translation, np.float64) + np.array([Mw[0][1], Mw[1][1], Mw[2][1]], np.float64) * float(self.a.length[self.bi])

    def point(self, side):
        """world position of the handle dot of one side ('L' / 'R')"""
        ov = self.override(side)
        if self.spec.kind == 'BONE':
            vals = dict(self.vals_key)
            vals.update({k: v for k, v in ov.items()})
            return self.key_cached + (self._point(vals) - self.fwd_key)
        d = Vector([ov.get(("location", i), self.vals_key[("location", i)]) - self.vals_key[("location", i)] for i in range(3)])
        return self.key_cached + np.array(self.P_eff.to_3x3() @ d, np.float64)


# ---------------------------------------------------------------------------------------------------------------------
# selection (kept in the runtime, mirrored to the f-curve keys so the Dope Sheet / Graph Editor show the same)
def spec_of_key(rt, skey):
    for sp in rt.specs:
        if sp.key == skey:
            return sp
    return None


def selected_frames(rt, spec):
    return sorted(rt.sel.get(spec.key, ()))


def mirror_selection(rt):
    """write the runtime selection to select_control_point (and the handle flags) of the driving channels' keys, so the Dope Sheet and the
    Graph Editor show what the path shows. PROTOTYPE ONLY: natively the selection IS the keyframe selection flags, there is nothing to mirror."""
    for sp in rt.specs:
        ob = bpy.data.objects.get(sp.owner)
        if ob is None:
            continue
        frames = rt.sel.get(sp.key, set())
        try:
            chans = driving_channels(ob, sp)
        except Exception:   # a path whose channels cannot be read this tick is skipped; the next tick tries again
            continue
        for ch in chans:
            for k in ch.fc.keyframe_points:
                f = int(round(k.co[0]))
                on = (f in frames) and abs(k.co[0] - f) < 1e-3
                if k.select_control_point != on:
                    k.select_left_handle = on
                    k.select_right_handle = on
                    k.select_control_point = on


SYNC_PER_TICK = 48           # REVIEW2: about 1 ms per timer tick at most


def sync_selection_from_fcurves(rt):
    """REVIEW2: the other direction of the mirror. When the key selection of a shown path's driving channels changes outside Motion View
    (Graph Editor, Dope Sheet, Ctrl+Z, a new key from I), the path selection follows, so tangent handles show on those keys. Before, a key
    selected in the Graph Editor never showed handles, and after Ctrl+Z of a slip the path selection pointed at a frame with no key (r6).
    A path seen for the first time keeps the selection it has (a file with every key selected must not show every handle at once)."""
    sigs = getattr(rt, "_selsig", None)
    if sigs is None:
        sigs = rt._selsig = {}
    seen = set()
    specs = list(rt.specs)
    if len(specs) > SYNC_PER_TICK:                         # many paths (Select All on a Rigify rig: 444): a slice per tick, round robin
        k = getattr(rt, "_selrr", 0) % len(specs)
        rt._selrr = k + SYNC_PER_TICK
        specs = (specs[k:] + specs[:k])[:SYNC_PER_TICK]
        seen = {sp.key for sp in rt.specs}                 # keep the signatures of the paths not looked at this time
    for sp in specs:
        ob = bpy.data.objects.get(sp.owner)
        if ob is None or not path_editable(rt, sp):
            continue
        try:
            chans = driving_channels(ob, sp)
        except Exception:   # same: skip the path, never break the selection sync
            continue
        frames, parts = set(), []
        for ch in chans:
            kp = ch.fc.keyframe_points
            n = len(kp)
            if not n:
                continue
            sel = np.zeros(n, bool)
            co = np.empty(n * 2, np.float64)
            kp.foreach_get("select_control_point", sel)
            kp.foreach_get("co", co)
            t = co[0::2]
            parts.append(np.concatenate([t[sel], [-1e9]]))
            r = np.round(t[sel])
            frames.update(int(f) for f, x in zip(r, t[sel]) if abs(x - f) < 1e-3)
        sig = np.concatenate(parts).tobytes() if parts else b""
        seen.add(sp.key)
        old = sigs.get(sp.key)
        sigs[sp.key] = sig
        if old is not None and old != sig:
            if frames:
                rt.sel[sp.key] = frames
            else:
                rt.sel.pop(sp.key, None)
            LOG.log("selection_from_fcurves", path=sp.label, frames=sorted(frames))     # REVIEW4: a selection the click did not make shows here
    for k in [k for k in sigs if k not in seen]:
        del sigs[k]


def set_selection(rt, new):
    rt.sel = {k: set(v) for k, v in new.items() if v}
    mirror_selection(rt)
    rt.redraw()


def click_select(rt, hit, extend=False):
    """click on a key or a handle: select that key. Shift: toggle it in the selection. Returns the new selection dict."""
    if hit is None or hit.kind == FRAME:
        return rt.sel
    k, f = hit.spec.key, int(hit.frame)
    if extend:
        new = {kk: set(v) for kk, v in rt.sel.items()}
        s = new.setdefault(k, set())
        if f in s:
            s.discard(f)
        else:
            s.add(f)
    else:
        new = {k: {f}}
    set_selection(rt, new)
    if f in rt.sel.get(k, ()):
        rt.last_selected = (k, f)                                 # the one ghost of "On Selected Keys"
    LOG.log("select", path=hit.spec.label, frame=f, extend=bool(extend), now=sorted(rt.sel.get(k, ())))   # REVIEW4
    return rt.sel


def select_all(rt, action='SELECT'):
    """Select every key of the shown paths (or none). The selection is mirrored to the f-curve keys by set_selection."""
    new = {}
    if action == 'TOGGLE':
        action = 'DESELECT' if any(rt.sel.values()) else 'SELECT'
    if action == 'SELECT':
        for sp in editable_specs(rt):                          # REVIEW4: not the keys of display-only paths (see selected_specs_frames)
            it = rt.drawer.paths.items.get(sp.key) if rt.drawer else None
            if it is None:
                continue
            pd = it["pd"]
            new[sp.key] = {int(f) for f in pd.frames[pd.iskey & pd.have]}
    set_selection(rt, new)


# ---------------------------------------------------------------------------------------------------------------------
# hit test
class Hit:
    """What pick() returns: the path, the kind (KEY, HANDLE_L, HANDLE_R, FRAME), the index into the path arrays (-1 for handles), the frame, the side."""
    __slots__ = ("spec", "kind", "index", "frame", "side", "dist")

    def __init__(self, spec, kind, index, frame, side=None, dist=0.0):
        self.spec, self.kind, self.index, self.frame, self.side, self.dist = spec, kind, index, int(frame), side, dist

    def same(self, o):
        return o is not None and self.spec.key == o.spec.key and self.kind == o.kind and self.frame == o.frame

    def __repr__(self):
        return "Hit(%s %s frame %d %s)" % (self.spec.label, self.kind, self.frame, self.side or "")


def handle_model_for(rt, spec, frame):
    """HandleModel, remembered per (path, frame, cache revision) so the draw callback and the hit test do not recompute it"""
    c = rt.cache
    rev = (c.arms[spec.owner].rev if spec.kind == 'BONE' and spec.owner in c.arms else (c.objs[spec.owner].rev if spec.owner in c.objs else -1))
    key = (spec.key, int(frame))
    ent = rt.hmemo.get(key)
    if ent is not None and ent[0] == rev:
        return ent[1]
    try:
        hm = HandleModel(c, spec, frame)
    except Exception:   # a model that cannot be built (missing keys, odd rig) means no handles for this key, not an error in the draw callback
        hm = None
    if hm is not None and not hm.ok:
        hm = None
    pts = None
    if hm is not None:
        try:
            pts = dict(key=hm.key_cached, L=hm.point('L'), R=hm.point('R'), types=hm.types, mode=hm.mode)
        except Exception:   # same: no handle dots for this key
            pts = None
    rt.hmemo[key] = (rev, pts)
    return pts


def handles_allowed(rt, spec):
    """memory of M.DragSession.refusal for the handles of one path: None = fine, else the reason. Cleared with every target refresh."""
    ent = rt.refmemo.get(spec.key)
    if ent is None:
        try:
            ob = bpy.data.objects.get(spec.owner)
            ds = M.DragSession.__new__(M.DragSession)
            ds.ob, ds.spec = ob, spec
            why = ds.refusal(False)
        except Exception as e:   # a refusal that cannot be computed is shown as a refusal (the key stays untouched)
            why = "cannot edit: %r" % (e,)
        rt.refmemo[spec.key] = ent = (why,)
    return ent[0]


def visible_handle_keys(rt, now=None):
    """[(spec, frame)] whose tangent handles are shown or can still be grabbed: selected keys, keys whose hover fade is alive (the hovered key
    and, during the grace and the fade-out, the one the mouse just left: this lets the mouse travel from a key to its handle dot), the dragged key"""
    out, seen = [], set()

    def add(sp, f):
        if sp is not None and (sp.key, f) not in seen:
            seen.add((sp.key, f))
            out.append((sp, f))
    for sp in rt.specs:
        for f in rt.sel.get(sp.key, ()):
            add(sp, f)
    for fk in rt.fades.keys('handles'):
        if rt.fades.alive(fk, now):
            add(spec_of_key(rt, fk[1]), fk[2])
    if rt.edit is not None:
        add(rt.edit.spec, int(rt.edit.frame))
    return out


def handle_alpha(rt, spec, frame, now=None):
    """opacity of the tangent handles of one key: selected keys and the dragged key are simply there (1.0); a hovered key's handles follow
    their fade (mv_fade), so they never pop"""
    if int(frame) in rt.sel.get(spec.key, ()) or (rt.edit is not None and rt.edit.spec.key == spec.key and int(rt.edit.frame) == int(frame)):
        return 1.0
    return rt.fades.alpha(('handles', spec.key, int(frame)), now)


def mode_allows_edit(spec):
    """v3 (mode rules): a bone path is editable only in Pose Mode of its armature, an object path only in Object Mode. A pinned path is
    displayed in every mode but is a click target only where it can be edited, so it never swallows clicks meant for something else.
    PROTOTYPE ONLY: natively the mode is a property of the context the gizmo group polls with; there is no separate rule."""
    try:
        mode = bpy.context.mode
    except Exception:   # no context (stand-in): do not block
        return True
    if spec.kind == 'BONE':
        ob = bpy.data.objects.get(spec.owner)
        return mode == 'POSE' and ob is not None and ob.mode == 'POSE'
    return mode == 'OBJECT'


def path_editable(rt, spec):
    """REVIEW2: False for the head path of a connected bone (it is the parent's tip; the bone's own channels never move it).
    Such a path is still drawn, but it takes no click: slip / slide / spacing on it wrote the child's channels.
    v3: also False outside the mode where the path can be edited (mode_allows_edit)."""
    if not mode_allows_edit(spec):
        return False
    if spec.kind != 'BONE':
        return True
    ent = rt.refmemo.get(("editable",) + tuple(spec.key)) if rt is not None else None
    if ent is None:
        ob = bpy.data.objects.get(spec.owner)
        try:
            ok = ob is not None and point_mode(spec, ob) is not None
        except Exception:   # unreadable rig data: treat the path as not editable (safe: nothing is written)
            ok = False
        ent = (ok,)
        if rt is not None:
            rt.refmemo[("editable",) + tuple(spec.key)] = ent
    return ent[0]


BONE_YIELD_PX = 6.0          # REVIEW2: a frame dot gives way to a bone that close to the mouse (beyond the dot's own drawn size)


def _bone_segments_px(rt, rv3d, w, h, cur):
    """REVIEW2: screen segments of the visible bones of the tracked armatures at the playhead (from the cache), for the bone-yield rule"""
    A, B = [], []
    for a in rt.cache.arms.values():
        mats = a.mats.get(int(cur))
        if mats is None or len(mats) != len(a.length):
            continue
        vis = ~a.hidden
        if not vis.any():
            continue
        m = mats[vis]
        head = m[:, :3, 3].astype(np.float64)
        tip = head + m[:, :3, 1] * a.length[vis][:, None]
        pa, fa = project_to_region(rv3d, w, h, head)
        pb, fb = project_to_region(rv3d, w, h, tip)
        ok = fa & fb
        A.append(pa[ok]); B.append(pb[ok])
    if not A:
        return None
    return np.concatenate(A), np.concatenate(B)


def _near_bone(segs, m, px):
    if segs is None or not len(segs[0]):
        return False
    A, B = segs
    AB = B - A
    den = np.maximum((AB * AB).sum(1), 1e-12)
    t = np.clip(((m[None] - A) * AB).sum(1) / den, 0.0, 1.0)
    return bool(np.linalg.norm(A + AB * t[:, None] - m[None], axis=1).min() < px)


def _pick_cache(rt, region, rv3d):
    """All candidate points of all shown paths projected to the region in ONE numpy call, kept until the view, the region size or any path
    changes. A mouse move without such a change therefore projects nothing: it is one distance computation over the cached array. Before,
    every path was projected on every mouse move (12 ms with Rigify's 444 paths). Valid while the view matrix bytes, the region size and the
    identity of every path's PathData (rebuilt when that path's cache revision, range, colouring or ticks change, or the view turns more than 3 degrees with ticks on) are the same."""
    specs, pds = [], []
    for sp in rt.specs:
        if not path_editable(rt, sp):                          # REVIEW2: drawn, but not a click target
            continue
        it = rt.drawer.paths.items.get(sp.key)
        if it is None:
            continue
        specs.append(sp)
        pds.append(it["pd"])
    pm = np.array(rv3d.perspective_matrix, np.float64)
    cfgv = rt.cfg
    show_keys, show_dots = bool(getattr(cfgv, "show_keys", True)), bool(getattr(cfgv, "show_frame_dots", True))
    sig = (pm.tobytes(), region.width, region.height, show_keys, show_dots)       # v3: a path element that is switched off is not a target either
    pc = rt.pickcache
    if pc is not None and pc["sig"] == sig and len(pc["pds"]) == len(pds) and all(a is b for a, b in zip(pc["pds"], pds)):
        rt.pick_stats["hits"] += 1
        return pc
    rt.pick_stats["builds"] += 1
    if not pds:
        rt.pickcache = None
        return None
    sizes = [len(pd.frames) for pd in pds]
    offsets = np.concatenate([[0], np.cumsum(sizes)[:-1]]).astype(np.int64)
    pos = np.concatenate([np.nan_to_num(pd.pos) for pd in pds])
    xy, front = project_to_region(rv3d, region.width, region.height, pos)
    rt.pickcache = pc = dict(sig=sig, pds=pds, specs=specs, xy=xy, offsets=offsets, segs=None,
                             valid=np.concatenate([pd.have & np.where(pd.iskey, show_keys, show_dots) for pd in pds]) & front,
                             iskey=np.concatenate([pd.iskey for pd in pds]),
                             frames=np.concatenate([pd.frames for pd in pds]), spec_idx=np.repeat(np.arange(len(pds)), sizes))
    return pc


def _pick_bone_segments(rt, pc, region, rv3d, cur):
    """the projected bone segments of the bone-yield rule, kept with the pick cache (and rebuilt when the armature's cache or the current frame changes)"""
    key = (int(cur), tuple(a.rev for a in rt.cache.arms.values()))
    if pc["segs"] is None or pc["segs"][0] != key:
        pc["segs"] = (key, _bone_segments_px(rt, rv3d, region.width, region.height, cur))
    return pc["segs"][1]


def pick(rt, region, rv3d, mxy, cur_frame=None, now=None):
    """the one hit test: key points, tangent handle dots (of the visible keys) and plain frame dots -> Hit or None.
    Priority: a score = distance minus a bonus (key 2 px, handle 1 px, frame dot 0) plus a small penalty for the distance in frames from the
    playhead, lowest wins among points of one kind. A key beats a frame dot unless the dot is more than the key bonus closer (REVIEW4: the
    time penalty does not count across kinds), and on a path that swings out and back over itself the key (or dot) nearest in time to the
    playhead is taken.
    The bone-yield rule (REVIEW2): with the gizmo taking every press, a frame dot would swallow clicks meant for the bone under it, so a
    frame dot farther than its drawn size from the mouse gives way when a bone is within BONE_YIELD_PX of it.
    The projection of all points is cached (see _pick_cache): a mouse move without a view or data change projects nothing."""
    if rt.drawer is None or not rt.specs:
        return None
    s = TH.hit_scale()
    m = np.array(mxy, np.float64)
    cur = rt.cur_frame() if cur_frame is None else cur_frame
    best, bs = None, 1e18
    # REVIEW2: radii never smaller than what is drawn (a theme vertex size of 20 drew keys bigger than their 14 px hit radius)
    sc = TH.scale()
    key_r = max(KEY_RADIUS * s, TH.key_dot(False)[1] * sc * 0.5 + 3.0 * sc)
    handle_r = max(HANDLE_RADIUS * s, TH.handle_dot(False)[1] * sc * 0.5 + 3.0 * sc)
    # REVIEW2: a plain frame dot takes the click only on its drawn dot when a bone is under the mouse: with the gizmo taking every press,
    # the hips path swallowed 53 % of the clicks on each hand in the launcher's own side view (r2_routes)
    tight_r = (TH.frame_dot_size() * 0.5 + 2.0) * sc
    pc = _pick_cache(rt, region, rv3d)
    if pc is not None and len(pc["xy"]):
        d = np.linalg.norm(pc["xy"] - m[None], axis=1)
        d[~pc["valid"]] = 1e18
        rad = np.where(pc["iskey"], key_r, FRAME_RADIUS * s)
        ok = np.nonzero(d < rad)[0]
        if len(ok):
            far = ~pc["iskey"][ok] & (d[ok] > tight_r)         # REVIEW2: the bone-yield rule (computed only when needed)
            if far.any():
                segs = _pick_bone_segments(rt, pc, region, rv3d, cur)
                if _near_bone(segs, m, BONE_YIELD_PX * sc):
                    ok = ok[~far]
        if len(ok):
            isk = pc["iskey"][ok]
            score = d[ok] - np.where(isk, KEY_BONUS * s, 0.0) + 0.05 * np.abs(pc["frames"][ok] - cur)
            j = int(np.argmin(score))
            # REVIEW4: the time penalty only orders points of the SAME kind. Across kinds it let frame dots that sit on a key's pixel
            # win once they were 40 frames nearer the playhead than the key: a single key (the first one an animator sets) with the
            # playhead past frame 41, or a hold after the first key (location unchanged until the next key), where the later dots
            # cover the first key for every playhead after the hold. Now a key beats a frame dot whenever it is no more than
            # KEY_BONUS farther from the mouse, as the docstring says; the nearest-in-time rule still decides between keys and between dots.
            # The margin is at least the key's drawn radius (key, outline): a key is drawn over the frame dots, so a press anywhere on the
            # drawn key takes the key (measured on the keyed cube at the default size: 3 of 49 pixels of the first key's dot went to the
            # frame dot 0.7 px from its centre).
            if isk.any() and (~isk).any():
                kj, fj = np.nonzero(isk)[0], np.nonzero(~isk)[0]
                bk, bf = int(kj[np.argmin(score[kj])]), int(fj[np.argmin(score[fj])])
                margin = max(KEY_BONUS * s, (TH.key_dot(False)[1] + 2.0) * sc * 0.5)
                j = bk if d[ok][bk] - margin <= d[ok][bf] else bf
            g = int(ok[j])
            bs = float(score[j])
            si = int(pc["spec_idx"][g])
            li = g - int(pc["offsets"][si])
            best = Hit(pc["specs"][si], KEY if pc["iskey"][g] else FRAME, li, pc["frames"][g], None, float(d[g]))
    for sp, f in visible_handle_keys(rt, now):
        if handles_allowed(rt, sp):
            continue
        hm = handle_model_for(rt, sp, f)
        if hm is None:
            continue
        pts = np.stack([hm["L"], hm["R"]])
        xy, front = project_to_region(rv3d, region.width, region.height, pts)
        d = np.linalg.norm(xy - m[None], axis=1)
        for j, side in enumerate(('L', 'R')):
            if front[j] and d[j] < handle_r:                    # REVIEW2: handle_r (not below the drawn dot)
                score = d[j] - HANDLE_BONUS * s + 0.05 * abs(f - cur)
                if score < bs:
                    bs = float(score)
                    best = Hit(sp, HANDLE_L if side == 'L' else HANDLE_R, -1, f, side, float(d[j]))
    return best


# ---------------------------------------------------------------------------------------------------------------------
# the edit session
def _tag(rt_like, ob):
    try:
        ob.update_tag(refresh={'TIME'})
    except Exception:   # PROTOTYPE ONLY: tagging for re-evaluation is best effort; native code tags through the animation system
        pass


class EditSession(M.DragSession):
    """one gesture. begin = construction, update(...) any number of times, then finish() or cancel().
    KEY_MOVE        update(target_world)       moves the pose at that key (several keys of the same path move by the same world delta)
    KEY_SLIP_TIME   update(new_frame)          slips the key in time: frame changes, values and shape stay
    KEY_SLIDE_PATH  update(fractional_frame)   the key slides along the ORIGINAL path: new values = the original f-curves at that frame
    HANDLE_MOVE     update(target_world)       drags a tangent handle dot: writes handle VALUES only
    SPACING_SLIP    update(fractional_frame)   the dot of frame `frame` is dragged to the path point at that fractional frame: handle TIMES only
    update_mouse() maps the mouse to the right argument."""

    def __init__(self, cache, spec, frame, kind, cfg, side=None, two_bone=False, others=(), rt=None):
        """begin(): snapshot what the gesture may touch (DragSession does that for the bone's f-curves), find the neighbouring keys, take the original arc
        from the cache, and prepare the kind-specific data. Nothing is written here: the drag threshold is applied by the caller."""
        super().__init__(cache, spec, frame, cfg)
        self.kind, self.side, self.two_bone, self.rt = kind, side, bool(two_bone), rt
        self.others = []
        self.cur_frame = self.frame
        self.edit_frame = self.frame
        self.status = ""
        self.notes = []
        self.last_arg = None
        self.finished = False
        self.arc_frames = self.arc_pos = self.arc_have = None
        self.mode_cache = self.choose_mode(self.two_bone and kind == KEY_MOVE)
        if kind == KEY_MOVE:
            for f in others:
                if int(f) != self.frame:
                    try:
                        self.others.append(M.DragSession(cache, spec, f, cfg))
                    except Exception:   # a selected key that cannot start a session is left out of the multi-key move
                        pass
            self.edit_frame = self.frame
        if kind in (KEY_SLIP_TIME, KEY_SLIDE_PATH, SPACING_SLIP):
            self._arc()
        if kind == HANDLE_MOVE:
            self._init_handle()
        if kind == SPACING_SLIP:
            self._init_spacing()
        if kind == KEY_SLIDE_PATH:
            self._init_slide()
        self.timing_note = self._timing_risk() if kind in (KEY_SLIP_TIME, SPACING_SLIP) else ""     # REVIEW2

    # ---- REVIEW2: when can a timing edit NOT keep the world path?
    def _timing_risk(self):
        """A timing edit warps the time of this bone's (or object's) own curves only. The world path stays exactly where it is when every
        channel the point depends on shares the same key frames and handle time lengths, and nothing above it moves. Measured otherwise:
        2.6-5 mm on the walk's arm and leg tips (the hips move), 2.5 mm with per-channel Free handles, 71-76 mm with location keyed at
        1/13/25 and rotation at 1/7/13/19/25. Returns a short note for the status text, or ''."""
        try:
            ob = self.ob
            lo, hi = self.prev_key - 1e-3, self.next_key + 1e-3
            fcs = M.bone_fcurves(ob, self.spec.bone) if self.spec.kind == 'BONE' else list(C.iter_fcurves(ob))
            sets = set()
            for fc in fcs:
                if len(fc.keyframe_points) < 2:
                    continue
                sets.add(tuple(round(k.co[0], 3) for k in fc.keyframe_points if lo <= k.co[0] <= hi))
            if len(sets) > 1:
                return "channels keyed on different frames: the path may shift"
            if self.kind == SPACING_SLIP and getattr(self, "_seg", None):
                ab = np.array([(s_["a0"], s_["b0"]) for s_ in self._seg])
                if len(ab) > 1 and float(np.ptp(ab, axis=0).max()) > 1e-3:
                    return "handles of different lengths per channel: the path may shift"
            if self.spec.kind == 'BONE':
                b = ob.data.bones[self.spec.bone].parent
                while b is not None:
                    if any(len(fc.keyframe_points) > 1 for fc in M.bone_fcurves(ob, b.name)):
                        return "%s moves too: the path may shift a little" % b.name
                    b = b.parent
            if any('"' not in fc.data_path and len(fc.keyframe_points) > 1 for fc in C.iter_fcurves(ob)) and self.spec.kind == 'BONE':
                return "the armature object moves too: the path may shift a little"
            if self.spec.kind == 'OBJ' and ob.parent is not None:
                return "the parent may move: the path may shift a little"
        except Exception:   # the note is only advice for the status text: never let it block a gesture
            return ""
        return ""

    # ---- the original path between the neighbouring keys (positions from the cache at the start)
    def _arc(self):
        """Positions of the path between the neighbouring keys AS THEY ARE NOW, taken once at the start. The slide and the spacing slip map the mouse to
        this ORIGINAL arc (the live path changes during the gesture) so the target does not run away from the mouse."""
        lo, hi = int(math.floor(self.prev_key)), int(math.ceil(self.next_key))
        fr, pos, have = [], [], []
        for f in range(lo, hi + 1):
            p = None
            if self.spec.kind == 'BONE':
                m = self.a.mats.get(f)
                if m is not None:
                    mm = m[self.bi]
                    p = mm[:3, 3] if self.spec.point == 'HEAD' else mm[:3, 3] + mm[:3, 1] * self.a.length[self.bi]
            else:
                m = self.o.mats.get(f)
                if m is not None:
                    p = m[:3, 3]
            fr.append(f)
            have.append(p is not None)
            pos.append(np.array(p, np.float32) if p is not None else np.full(3, np.nan, np.float32))
        self.arc_frames, self.arc_pos, self.arc_have = np.array(fr), np.array(pos, np.float32), np.array(have, bool)

    # ---- refusal
    def refusal(self, two_bone=None):
        """None, or why this gesture cannot be done. Timing edits need no channel checks (they never move a value); spacing needs a Bezier / Linear
        segment on both sides; handle and key edits reuse v1's refusal (locks, constraints, IK, drivers) because they write values."""
        tb = self.two_bone if two_bone is None else two_bone
        why = M.data_refusal(self.ob)                      # REVIEW2: linked / not editable action, NLA tweak mode: for every kind
        if why:
            return why
        if self.kind == KEY_SLIP_TIME:
            return None
        if self.kind == SPACING_SLIP:
            if not self._seg:
                return "this part of the path has no Bezier segment on both sides to slip"
            return None
        if self.kind == HANDLE_MOVE:
            if self.choose_mode() not in ('LOC', 'AIM'):
                return "this point has no handles"
            why = super().refusal(False)
            if why:
                return why
            if not getattr(self, "kc", None):
                return "no key on the channels that drive this path point"
            return None
        return super().refusal(tb and self.kind == KEY_MOVE)

    # ---- HANDLE_MOVE
    def _init_handle(self):
        """Handle drag: take the handle values and key data at the start and the forward-model pose with the handle values (M_h0). `off` is the
        difference between the model and the cached key point so the drag is relative to what is shown."""
        self.hm = HandleModel(self.cache, self.spec, self.frame, base_mats=getattr(self, "M_orig", None))
        self.kc = self.hm.kc if self.hm.ok else []
        if not self.hm.ok:
            return
        hm = self.hm
        self.hv0 = hm.override(self.side)                                     # the handle values as they were at the start
        self.hkey0 = {(ch.prop, ch.idx): (ch.fc.keyframe_points[ki].co[0], ch.fc.keyframe_points[ki].co[1],
                                          ch.fc.keyframe_points[ki].handle_left[:], ch.fc.keyframe_points[ki].handle_right[:],
                                          ch.fc.keyframe_points[ki].handle_left_type, ch.fc.keyframe_points[ki].handle_right_type) for ch, ki in hm.kc}
        self.p_handle0 = hm.point(self.side)
        if self.spec.kind == 'BONE':
            vals = dict(hm.vals_key)
            vals.update(self.hv0)
            self.M_h0 = hm.world_matrix(vals)
            self.off = self.p_handle0 - hm._point(vals)                       # forward model -> shown position
            self.head_h0 = np.array(self.M_h0.translation, np.float64)
            self.tip_h0 = self.head_h0 + np.array([self.M_h0[0][1], self.M_h0[1][1], self.M_h0[2][1]], np.float64) * float(self.a.length[self.bi])
        self.types_done = False
        self.touched = {self.spec.bone} if self.spec.kind == 'BONE' else {None}

    def _first_handle_write(self):
        """handle types behave like curve editing: Auto / Auto Clamped -> Aligned (both handles), Vector -> Free (this one), Aligned and Free stay.
        Setting a type can make Blender recompute a handle: the times are written back from the start values."""
        for ch, ki in self.kc:
            k = ch.fc.keyframe_points[ki]
            lt, rt_ = k.handle_left_type, k.handle_right_type
            mine = lt if self.side == 'L' else rt_
            if mine in ('AUTO', 'AUTO_CLAMPED'):
                k.handle_left_type, k.handle_right_type = 'ALIGNED', 'ALIGNED'
            elif mine == 'VECTOR':
                if self.side == 'L':
                    k.handle_left_type = 'FREE'
                else:
                    k.handle_right_type = 'FREE'
            t0 = self.hkey0[(ch.prop, ch.idx)]
            k.handle_left[0], k.handle_left[1] = t0[2][0], t0[2][1]
            k.handle_right[0], k.handle_right[1] = t0[3][0], t0[3][1]
        self.types_done = True

    def _update_handle(self, T):
        """Inverse of HandleModel: target point -> channel values (same solve as v1: translate, or aim_rotation) -> written into the handle VALUE only.
        Times and key values are never touched, which is what keeps the path through the key. Types follow curve editing (first write):
        Auto -> Aligned, Vector -> Free; Aligned mirrors the opposite handle with the same slope and its own time length.
        No fc.update(): it would re-align or re-type handles with its own selection rules (see M.safe_update)."""
        hm = self.hm
        which = 'LOC' if self.mode_cache == 'LOC' else 'ROT'
        Tf = np.asarray(T, np.float64) - (self.off if self.spec.kind == 'BONE' else 0.0)
        if self.spec.kind == 'BONE':
            if self.mode_cache == 'LOC':
                Mn = Matrix(self.M_h0)
                Mn.translation = Vector(np.array(self.M_h0.translation, np.float64) + (Tf - (self.head_h0 if self.spec.point == 'HEAD' else self.tip_h0)))
                Mn = np.array(Mn, np.float32)
            else:
                Mn = M.aim_rotation(np.array(self.M_h0, np.float32), self.tip_h0 - self.head_h0, Tf - self.head_h0)
            basis = M.bone_basis(self.ob, self.a, self.spec.bone, self.frame, Mn, None, self.M_orig)
            vals = M.channels_of(basis, self.ob.pose.bones[self.spec.bone], self.ob, self.spec.bone, self.frame, which, prev=self.hv0)
        else:
            d = Vector(np.asarray(T, np.float64) - self.p_handle0)
            local_delta = hm.P_eff.to_3x3().inverted() @ d
            vals = {("location", i): self.hv0[("location", i)] + float(local_delta[i]) for i in range(3) if ("location", i) in self.hv0}
        if not self.types_done:
            self._first_handle_write()
        for ch, ki in self.kc:
            v = vals.get((ch.prop, ch.idx))
            if v is None:
                continue
            k = ch.fc.keyframe_points[ki]
            t0 = self.hkey0[(ch.prop, ch.idx)]
            kv, kt = t0[1], t0[0]
            if self.side == 'L':
                k.handle_left[1] = v
                if k.handle_left_type == 'ALIGNED' and k.handle_right_type == 'ALIGNED':
                    dt_s, dt_o = t0[2][0] - kt, t0[3][0] - kt
                    if abs(dt_s) > 1e-9:
                        k.handle_right[1] = kv + (v - kv) * dt_o / dt_s
            else:
                k.handle_right[1] = v
                if k.handle_left_type == 'ALIGNED' and k.handle_right_type == 'ALIGNED':
                    dt_s, dt_o = t0[3][0] - kt, t0[2][0] - kt
                    if abs(dt_s) > 1e-9:
                        k.handle_left[1] = kv + (v - kv) * dt_o / dt_s

    # ---- SPACING_SLIP
    def _init_spacing(self):
        """Spacing slip: per driving channel, find the Bezier segment around the dragged frame and keep its original numbers (times, values,
        handle lengths a0, b0). Held (Constant) segments are skipped; a Linear one is converted on the first write."""
        self.chans = driving_channels(self.ob, self.spec, self.choose_mode())
        self._seg = []
        self._normalised = False
        self._converted = []
        f = float(self.frame)
        for ch in self.chans:
            kp = ch.fc.keyframe_points
            prev = [i for i, k in enumerate(kp) if k.co[0] < f - 1e-3]
            nxt = [i for i, k in enumerate(kp) if k.co[0] > f + 1e-3]
            if not prev or not nxt or any(abs(k.co[0] - f) < 1e-3 for k in kp):
                continue
            i0, i1 = prev[-1], nxt[0]
            k0, k1 = kp[i0], kp[i1]
            if k0.interpolation == 'CONSTANT':
                continue
            t0, t1 = k0.co[0], k1.co[0]
            self._seg.append(dict(ch=ch, i0=i0, i1=i1, t0=t0, t1=t1, v0=k0.co[1], v1=k1.co[1], interp=k0.interpolation,
                                  a0=k0.handle_right[0] - t0, b0=t1 - k1.handle_left[0], hv0=k0.handle_right[1], hv1=k1.handle_left[1]))
        self.touched = {self.spec.bone} if self.spec.kind == 'BONE' else {None}

    def _prepare_spacing(self):
        """first write: make every segment a Bezier whose handles cannot cross (the spatial path stays exactly where it is)"""
        for s in self._seg:
            kp = s["ch"].fc.keyframe_points
            k0, k1 = kp[s["i0"]], kp[s["i1"]]
            L = s["t1"] - s["t0"]
            if s["interp"] != 'BEZIER':
                k0.interpolation = 'BEZIER'
                third = L / 3.0
                k0.handle_right[0], k0.handle_right[1] = s["t0"] + third, s["v0"] + (s["v1"] - s["v0"]) / 3.0
                k1.handle_left[0], k1.handle_left[1] = s["t1"] - third, s["v1"] - (s["v1"] - s["v0"]) / 3.0
                s["a0"] = s["b0"] = third
                s["hv0"], s["hv1"] = k0.handle_right[1], k1.handle_left[1]
                self._converted.append(s["interp"])
            elif s["a0"] + s["b0"] > L * (1 + 1e-6):                  # Blender would scale both handles when it draws: bake that in (values scale too)
                fac = L / (s["a0"] + s["b0"])
                s["hv0"] = s["v0"] + (s["hv0"] - s["v0"]) * fac
                s["hv1"] = s["v1"] + (s["hv1"] - s["v1"]) * fac
                s["a0"] *= fac
                s["b0"] *= fac
                k0.handle_right[1], k1.handle_left[1] = s["hv0"], s["hv1"]
                self._normalised = True
            for kk in (k0, k1):
                kk.handle_left_type, kk.handle_right_type = 'FREE', 'FREE'
            k0.handle_right[0], k0.handle_right[1] = s["t0"] + s["a0"], s["hv0"]       # types may have recomputed: write the start state again
            k1.handle_left[0], k1.handle_left[1] = s["t1"] - s["b0"], s["hv1"]
        if self._converted:
            self.notes.append("segment was %s: converted to Bezier" % "/".join(sorted(set(x.title() for x in self._converted))))

    def _update_spacing(self, f_star):
        """Per channel: u* = the Bezier parameter whose ORIGINAL time is the path frame f* under the mouse; then new handle time lengths (a, b) so that
        the NEW time at u* equals the dragged frame (spacing_solve). Only handle times are written, so the curve in value space, and the
        path, are unchanged: the dots slide along it. The mapping f* -> u* uses the original handles on purpose: the target must not move with the edit."""
        if not getattr(self, "_prepared", False):
            self._prepare_spacing()
            self._prepared = True
        f_d = float(self.frame)
        self.spacing_report = []
        for s in self._seg:
            t0, t1 = s["t0"], s["t1"]
            fs = min(max(float(f_star), t0 + 1e-3), t1 - 1e-3)
            u = solve_u(t0, t1, s["a0"], s["b0"], fs)
            a, b, g, clamped = spacing_solve(t0, t1, s["a0"], s["b0"], u, f_d)
            kp = s["ch"].fc.keyframe_points
            kp[s["i0"]].handle_right[0] = t0 + a
            kp[s["i1"]].handle_left[0] = t1 - b
            self.spacing_report.append(dict(u=u, a=a, b=b, g=g, clamped=clamped, f_star=fs, achieved=time_at(t0, t1, a, b, u)))
        self.edit_frame = self.frame

    # ---- KEY_SLIDE_PATH
    def _init_slide(self):
        """Slide along the path: remember the channels of the key and the ORIGINAL snapshots to evaluate (the curves change while dragging)."""
        self.slide_chans = []
        if self.spec.kind == 'BONE':
            fcs = M.bone_fcurves(self.ob, self.spec.bone)
        else:
            fcs = list(C.iter_fcurves(self.ob))
        orig = self.snaps.get(self.spec.bone if self.spec.kind == 'BONE' else None, {})
        for fc in fcs:
            i = key_index(fc, self.frame)
            if i is not None and (fc.data_path, fc.array_index) in orig:
                self.slide_chans.append((fc, i, orig[(fc.data_path, fc.array_index)]))
        self.touched = {self.spec.bone} if self.spec.kind == 'BONE' else {None}

    def _update_slide(self, f_frac):
        """New key values = the original curves at the fractional frame, handles shifted by the same delta (the shape of the key is kept), then
        safe_update so Auto neighbours follow. The frame never changes. The residual (curves of other bones moving with time) is
        corrected afterwards by _slide_onto_arc."""
        lo, hi = self.prev_key + 1e-3, self.next_key - 1e-3
        f = min(max(float(f_frac), lo), hi)
        self.slide_at = f
        for fc, i, snap in self.slide_chans:
            k = fc.keyframe_points[i]
            v = eval_snapshot(snap, f)
            if v is None:
                continue
            d = v - k.co[1]
            k.co[1] = v
            k.handle_left[1] += d
            k.handle_right[1] += d
        for fc, i, snap in self.slide_chans:
            M.safe_update(fc)
        self.slide_err = self._slide_onto_arc(f)                                  # REVIEW2

    # ---- REVIEW2: the key must land ON the old world path
    def _arc_point(self, f):
        """the original world path at a fractional frame: Catmull-Rom through the cached frames of the arc (taken at the start)"""
        fr, P, hv = self.arc_frames, self.arc_pos, self.arc_have
        if fr is None or not len(fr):
            return None
        i = int(math.floor(f)) - int(fr[0])
        t = f - math.floor(f)
        n = len(fr)
        if i < 0 or i >= n:
            return None
        idx = [min(max(i + k, 0), n - 1) for k in (-1, 0, 1, 2)]
        if not all(hv[j] for j in idx):
            return None
        p0, p1, p2, p3 = (P[j].astype(np.float64) for j in idx)
        return 0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t * t * t)

    def _slide_onto_arc(self, f):
        """Sampling the bone's own curves at the fractional frame puts the key on the old path only when nothing else moves with time.
        Measured before this fix: 31-76 mm off the walk's arm and leg tips (the hips move), 3.9 mm on Rigify's FK arm, 251 mm for a
        rotation key with the location keyed on other frames. Here the point is then aimed (tip) or moved (head) onto the old world path,
        with the parents at the key frame, writing only keys that exist at this frame. Returns the remaining error in metres (or None)."""
        if self.spec.kind != 'BONE':
            return None                                   # objects: exact without a parent (the common case); left as it was otherwise
        T = self._arc_point(f)
        mode = self.choose_mode()
        if T is None or mode not in ('LOC', 'AIM'):
            return None
        ob, bone = self.ob, self.spec.bone
        pb = ob.pose.bones[bone]
        fm = fc_map(ob, bone)

        def point_now():
            Mw_ = pose_world(ob, self.a, bone, self.frame, basis_from_values(pb, pose_values(pb, fm, self.frame)), self.M_orig)
            h_ = np.array(Mw_.translation, np.float64)
            y_ = np.array([Mw_[0][1], Mw_[1][1], Mw_[2][1]], np.float64)
            return Mw_, h_, (h_ if self.spec.point == 'HEAD' else h_ + y_ * float(self.a.length[self.bi]))
        Mw, head, p1 = point_now()
        err = float(np.linalg.norm(p1 - T))
        if err < 1e-4:
            return err
        which = 'LOC' if mode == 'LOC' else 'ROT'
        props = [("location", 3)] if which == 'LOC' else [rot_prop(pb)]
        need = [(p, i) for p, n in props for i in range(n)]
        if not all((p, i) in fm and key_index(fm[(p, i)], self.frame) is not None for p, i in need):
            return err                                    # a channel without a key here: do not insert one, leave the error (status says it)
        if which == 'LOC':
            Mn = Matrix(Mw)
            Mn.translation = Vector(head + (T - p1))
        else:
            Mn = M.aim_rotation(np.array(Mw, np.float32), p1 - head, T - head)
        self._write_bone(bone, np.array(Mn, np.float32), which)
        return float(np.linalg.norm(point_now()[2] - T))  # what is left: an aimed tip cannot leave its sphere around the head

    # ---- the one update
    def update(self, arg=None, two_bone=None, budget=0.012, fill=True):
        """The one entry point per mouse move; `arg` depends on the kind (world target, new frame, fractional frame). KEY_MOVE delegates to v1's
        DragSession.update; the others are the arc / timing writers above. Always ends with _after_write (dirty the span) and a budgeted refill
        of the span so the path follows the mouse live."""
        t0 = time.perf_counter()
        self.last_arg = arg
        kind = self.kind
        if kind == KEY_MOVE:
            tb = self.two_bone if two_bone is None else two_bone
            T = np.asarray(arg, np.float32)
            delta = T - self.p0
            res = super().update(T, two_bone=tb, budget=budget, fill=fill)
            for o in self.others:
                res2 = o.update(o.p0 + delta, two_bone=tb, budget=budget, fill=fill)
            self.status = ""
            return res
        if kind == HANDLE_MOVE:
            if not self.hm.ok:
                return None
            self._update_handle(arg)
            self.moved = True
        elif kind == KEY_SLIP_TIME:
            nf = int(round(arg))
            nf = min(max(nf, int(math.floor(self.prev_key)) + 1), int(math.ceil(self.next_key)) - 1) if self.keys else nf
            self._restore_all()
            self.touched = {self.spec.bone} if self.spec.kind == 'BONE' else {None}
            self.last_retimed = M.retime_key(self.ob, self.spec.bone if self.spec.kind == 'BONE' else None, self.frame, nf)
            self.cur_frame = nf
            self.edit_frame = nf
            self.moved = nf != self.frame
            self.status = "frame %d → %d" % (self.frame, nf) + ("  (%s)" % self.timing_note if self.timing_note else "")     # REVIEW2
        elif kind == KEY_SLIDE_PATH:
            self._update_slide(arg)
            self.moved = True
            self.status = "slide: frame %d at %.2f" % (self.frame, self.slide_at)
            if getattr(self, "slide_err", None) is not None and self.slide_err > 1e-3:          # REVIEW2: say when the key could not reach the path
                self.status += "  (%.0f mm off the path: the parents move, or a channel has no key here)" % (self.slide_err * 1e3)
        elif kind == SPACING_SLIP:
            if not self._seg:
                return None
            self._update_spacing(arg)
            self.moved = True
            self.status = "slip spacing: frame %d at %.2f%s" % (self.frame, arg, " (limit)" if any(r["clamped"] for r in self.spacing_report) else "")
            if self.timing_note:                                                  # REVIEW2
                self.status += "  (%s)" % self.timing_note
            if self.notes:                                                        # REVIEW2: TRY_ME promised "the status says so" for a
                self.status += "  (%s)" % "; ".join(self.notes)                   # Linear segment turned Bezier; the note was never shown
        t1 = time.perf_counter()
        self._after_write()
        if fill:
            if self.rt is not None and getattr(self.rt.cfg, "edit_ghost", 'OFF') != 'OFF':
                self.cache.want_mesh.add(int(self.edit_frame))      # v3: the ghost's frame follows the gesture (slip in time): its mesh is filled in THIS update,
                self.cache.obj_only_frames.discard(int(self.edit_frame))    # REVIEW4: the character meshes want it (PoseCache.mesh_wants)
                                                                    # so the ghost never waits for the 0.25 s refresh (that wait was the Shift-drag flicker)
            self.cache.fill_slice(budget, playhead=self.cur_frame, only_frames=self._span_frames())
        self.times.append((t1 - t0, time.perf_counter() - t1))
        return kind

    def update_mouse(self, region, rv3d, mxy, alt=None):
        """map the mouse to this gesture's argument and update"""
        w, h = region.width, region.height
        kind = self.kind
        if kind in (KEY_MOVE, HANDLE_MOVE):
            ro, rd, vd = mouse_ray(rv3d, w, h, mxy)
            p = self.p0 if kind == KEY_MOVE else self.p_handle0
            T = M.plane_hit(ro, rd, p, vd)
            tb = None if alt is None else bool(alt)
            return self.update(T, two_bone=tb)
        xy, front = project_to_region(rv3d, w, h, np.nan_to_num(self.arc_pos))
        have = self.arc_have & front
        lo, hi = (self.prev_key + 1, self.next_key - 1) if kind == KEY_SLIP_TIME else (self.prev_key, self.next_key)
        fr, d = nearest_on_polyline(xy, self.arc_frames, have, mxy, None, None)
        if fr is None:
            return None
        if kind == KEY_SLIP_TIME:
            return self.update(fr)
        return self.update(fr)

    def mark_text(self):
        return self.status

    # ---- end
    def cancel(self):
        for o in self.others:
            o.cancel()
        super().cancel()
        self.moved = False
        self.finished = True

    def finish(self):
        """a gesture that moved something ends here: the caller refreshes selection; the hidden scene is released by the runtime"""
        self.finished = True
        for o in self.others:
            o.moved = o.moved
        return self.moved


# ---------------------------------------------------------------------------------------------------------------------
# key operations used by the menu and by the tests
def editable_specs(rt):
    """REVIEW4: the shown paths that can be edited here (mode rules, connected heads) and whose data may be written (not linked, not in NLA
    tweak mode). The menu, tool shelf and sidebar operators act on these only: a pinned path shown outside its mode is display only."""
    return [sp for sp in rt.specs if _spec_writable(rt, sp)]


def _spec_writable(rt, sp):
    ob = bpy.data.objects.get(sp.owner)
    return ob is not None and path_editable(rt, sp) and not M.data_refusal(ob)


def selected_specs_frames(rt):
    """(spec, frame) of the selected keys of the editable paths. REVIEW4: before, Delete Key and Set Handle Type also acted on the selected
    keys of display-only paths (measured: Delete Key in Pose Mode removed a key of the pinned Ball, whose path is display only there).
    Only paths with a selection are tested, so the operator polls stay cheap with hundreds of paths."""
    out = []
    for sp in rt.specs:
        fs = rt.sel.get(sp.key)
        if fs and _spec_writable(rt, sp):
            out.extend((sp, f) for f in sorted(fs))
    return out


def set_handle_type(rt, htype):
    """handle type of the selected path keys (both handles of every driving channel). Returns the number of keys changed."""
    n = 0
    for sp, f in selected_specs_frames(rt):
        ob = bpy.data.objects.get(sp.owner)
        if ob is None:
            continue
        for ch, ki in keyed(driving_channels(ob, sp), f):
            k = ch.fc.keyframe_points[ki]
            k.handle_left_type = htype
            k.handle_right_type = htype
            if htype != 'FREE':
                M.safe_update(ch.fc)
            n += 1
        _refresh_after_edit(rt, sp, f)
    rt.hmemo.clear()
    return n


def delete_keys(rt, items=None):
    """delete the selected path keys (the whole key: every channel of the bone, or of the object, at that frame). Returns how many."""
    n = 0
    for sp, f in (items if items is not None else selected_specs_frames(rt)):
        ob = bpy.data.objects.get(sp.owner)
        if ob is None:
            continue
        fcs = M.bone_fcurves(ob, sp.bone) if sp.kind == 'BONE' else list(C.iter_fcurves(ob))
        hit = False
        for fc in fcs:
            i = key_index(fc, f)
            if i is not None:
                fc.keyframe_points.remove(fc.keyframe_points[i])
                M.safe_update(fc)
                hit = True
        if hit:
            n += 1
            rt.sel.get(sp.key, set()).discard(int(f))
            _refresh_after_edit(rt, sp, f, whole=True)
    rt.hmemo.clear()
    return n


def insert_key(rt, spec, frame, key_type='KEYFRAME'):
    """insert a key on the path at `frame`, with the pose that is there now (no movement). Returns the session or None."""
    s = M.DragSession(rt.cache, spec, frame, rt.cfg, insert=True, key_type=key_type)
    if not s.movable() or s.is_key:
        return None
    if s.refusal(False):
        return None
    s.update(s.p0, budget=1.0)
    rt.hmemo.clear()
    return s


def _refresh_after_edit(rt, sp, frame, whole=False):
    """tell the cache that the f-curves of this path changed (neighbouring keys bound the span)"""
    c = rt.cache
    ob = bpy.data.objects.get(sp.owner)
    if sp.kind == 'BONE':
        a = c.arms[sp.owner]
        old = a.scan
        a.scan, a.sig = C.scan_object(ob)
        lo, hi = -1e9, 1e9
        c.invalidate_frames(sp.owner, sp.bone, lo, hi) if whole else None
        if not whole:
            ks = C.key_frames_of_bone(a, sp.bone)
            p = max([k for k in ks if k < frame - 1e-3], default=c.window[0])
            q = min([k for k in ks if k > frame + 1e-3], default=c.window[1])
            c.invalidate_frames(sp.owner, sp.bone, p, q)
        a.static = C.static_snapshot(ob, a.scan, True)
    else:
        o = c.objs.get(sp.owner)
        if o is not None:
            o.scan, o.sig = C.scan_object(ob)
            for f in o.valid:
                o.valid[f] = False
            o.rev += 1
            o.static = C.static_snapshot(ob, o.scan, False)
    c.fill_slice(0.05)
