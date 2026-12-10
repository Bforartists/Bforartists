"""Helpers for tests that work on the rig itself (version 3). Runs inside Bforartists (bpy). No bone names and no joint names live here:
every name comes from the rig map or from the rig's own data (bones, constraints, custom properties).
Used by check_map.py (hinge axis check) and rig_tests.py (rig-level tests)."""
import math
import numpy as np
import bpy
from mathutils import Matrix, Quaternion


# ---- measuring the rig (independent of the puppet read) ---------------------------------------
def def_points(R):
    """world head and tail of every deform bone of the control armature (m)"""
    ob = R.ob; Mw = np.array(ob.matrix_world); pts = []
    for pb in ob.pose.bones:
        if not ob.data.bones[pb.name].use_deform: continue
        for v in (pb.head, pb.tail): pts.append(Mw[:3, :3] @ np.array(v) + Mw[:3, 3])
    return np.array(pts)


def mesh_points(R):
    """evaluated vertices (world, m) of every mesh the map names, concatenated"""
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for name in R.map["meshes"]:
        ob = bpy.data.objects[name]; ev = ob.evaluated_get(dg)
        n = len(ev.data.vertices); a = np.empty(n * 3, np.float32); ev.data.vertices.foreach_get("co", a)
        Mo = np.array(ob.matrix_world); out.append(a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3])
    return np.concatenate(out)


def maxd(a, b): return float(np.linalg.norm(a - b, axis=1).max() * 1e3)


# ---- whole-pose snapshot (every pose bone channel and every numeric custom property of pose bones) ----
def snap_all(R):
    s = {}
    for p in R.ob.pose.bones:
        s[p.name] = (tuple(p.location), tuple(p.rotation_quaternion), tuple(p.rotation_euler), tuple(p.rotation_axis_angle), tuple(p.scale),
                     {k: p[k] for k in p.keys() if isinstance(p[k], (int, float, bool))})
    return s


def restore_all(R, s):
    for n, v in s.items():
        p = R.ob.pose.bones[n]
        p.location, p.rotation_quaternion, p.rotation_euler, p.rotation_axis_angle, p.scale = v[:5]
        for k, x in v[5].items(): p[k] = x
    bpy.context.view_layer.update()


# ---- user-style edits of a control ------------------------------------------------------------
def free_rot_axes(R, c):
    """indices (0 x, 1 y, 2 z) of the rotation axes the control may turn about (not locked)"""
    pb = R.ob.pose.bones[c]
    if pb.rotation_mode == 'AXIS_ANGLE': return [0, 1, 2]
    return [i for i in range(3) if not pb.lock_rotation[i]]


def free_loc_axes(R, c):
    pb = R.ob.pose.bones[c]; return [i for i in range(3) if not pb.lock_location[i]]


def set_rot(R, c, axis, deg):
    """turn a control by deg about its own local axis (0, 1, 2), composed with what it has now"""
    p = R.ob.pose.bones[c]; m = Matrix.Rotation(math.radians(deg), 4, "XYZ"[axis])
    if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = p.rotation_quaternion @ m.to_quaternion()
    elif p.rotation_mode == 'AXIS_ANGLE':
        q = Quaternion(p.rotation_axis_angle[1:], p.rotation_axis_angle[0]) @ m.to_quaternion(); a, ang = q.to_axis_angle(); p.rotation_axis_angle = (ang, *a)
    else: e = p.rotation_euler.to_matrix() @ m.to_3x3(); p.rotation_euler = e.to_euler(p.rotation_mode, p.rotation_euler)


def add_loc(R, c, vec):
    p = R.ob.pose.bones[c]; p.location = tuple(np.array(p.location) + np.array(vec, float))


def _head_world(R, c):
    return np.array(R.Mw[:3, :3]) @ np.array(R.ob.pose.bones[c].head) + R.Mw[:3, 3]


def loc_jacobian(R, c, eps=0.01):
    """finite-difference map from the control's basis location (its own channels) to the world position of its head, 3x3"""
    p = R.ob.pose.bones[c]; loc0 = np.array(p.location); R.vl.update(); h0 = _head_world(R, c); J = np.zeros((3, 3))
    for i in range(3):
        v = loc0.copy(); v[i] += eps; p.location = tuple(v); R.vl.update(); J[:, i] = (_head_world(R, c) - h0) / eps
    p.location = tuple(loc0); R.vl.update(); return J


def move_world(R, c, dw):
    """move a control so that its head moves by the world vector dw (m), through its free location channels (solved from a finite difference)"""
    free = free_loc_axes(R, c)
    if not free: return False
    J = loc_jacobian(R, c)[:, free]
    d, *_ = np.linalg.lstsq(J, np.array(dw, float), rcond=None)
    v = np.zeros(3); v[free] = d; add_loc(R, c, v); R.vl.update(); return True


def axis_most_aligned(R, c, world_dir):
    """the control's local rotation axis (0, 1, 2) whose world direction is closest to world_dir, among the free ones"""
    pb = R.ob.pose.bones[c]; M = np.array(pb.matrix)[:3, :3]; Mr = np.array(R.Mw)[:3, :3] @ M
    best, bv = None, -1.0
    for i in free_rot_axes(R, c):
        a = Mr[:, i] / (np.linalg.norm(Mr[:, i]) + 1e-12); v = abs(float(a @ world_dir))
        if v > bv: best, bv = i, v
    return best


# ---- which controls the map writes, and the rest of the tree above them -------------------------
def written_controls(R):
    """every control the tool writes in FK, in IK and for the body (from the map's own plan)"""
    names = []
    for mode in ("fk", "ik"):
        for it in R.plan(mode):
            if it[0] not in names: names.append(it[0])
    return names


def ancestors_of(R, names):
    out = []
    for c in names:
        b = R.bones[c].parent
        while b is not None:
            if b.name not in out and b.name not in names: out.append(b.name)
            b = b.parent
    return out


def matrix_basis(R, c): return Matrix(R.ob.pose.bones[c].matrix_basis)


def basis_change(M0, M1):
    """(location change in mm, rotation change in degrees) between two basis matrices"""
    dl = float((M1.to_translation() - M0.to_translation()).length * 1e3)
    q0 = M0.to_quaternion(); q1 = M1.to_quaternion(); a = q0.rotation_difference(q1).angle
    return dl, math.degrees(min(a, 2 * math.pi - a))


def rot_axis_angle(Rd):
    """axis and angle (rad) of a small rotation matrix"""
    v = np.array([Rd[2, 1] - Rd[1, 2], Rd[0, 2] - Rd[2, 0], Rd[1, 0] - Rd[0, 1]]) / 2.0
    s = np.linalg.norm(v); c = (np.trace(Rd) - 1.0) / 2.0
    ang = math.atan2(s, c)
    return (v / s if s > 1e-12 else np.zeros(3)), ang
