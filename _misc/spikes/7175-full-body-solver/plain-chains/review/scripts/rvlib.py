"""Review library (independent of the tester's test code). Imports only the frozen kit (puppet.py) and the tester's auto_map / PlainRig,
which are the objects under review. Every measurement here reads Blender data directly (pose bone heads/tails, evaluated mesh)."""
import sys, os, json, math, time
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/review/")
PC = (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/")
sys.path.insert(0, PC + "code"); sys.path.insert(0, PC + "scripts")
import numpy as np
import bpy
from mathutils import Matrix, Vector, Quaternion, Euler
import puppet as pp
from plain import auto_map, PlainRig      # the description generator and the root workaround under review

os.makedirs(RV + "out/maps", exist_ok=True); os.makedirs(RV + "tmp", exist_ok=True)


def args(): return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arm_ob(): return [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]


def mesh_obs(): return [o for o in bpy.data.objects if o.type == 'MESH']


def build(tag, merged=True, edit_map=None):
    arm = arm_ob(); m, g = auto_map(arm, [o.name for o in mesh_obs()], tag, merged)
    if edit_map: edit_map(m)
    p = RV + "out/maps/%s_%s.json" % (tag, "merged" if merged else "strict")
    json.dump(m, open(p, "w"), indent=1)
    R = PlainRig(p, RV + "tmp")
    return R, m


def J(R):
    """world positions of every puppet joint, read straight from the pose bones (not through the kit's reader)"""
    Mw = np.array(R.ob.matrix_world); out = []
    for n in R.S.names:
        e = R.map["joints"][n]; pb = R.ob.pose.bones[e["bone"]]
        v = pb.head if e["end"] == "head" else pb.tail
        out.append(Mw[:3, :3] @ np.array(v) + Mw[:3, 3])
    return np.array(out)


def MESH():
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for ob in mesh_obs():
        ev = ob.evaluated_get(dg); n = len(ev.data.vertices); a = np.empty(n * 3, np.float32); ev.data.vertices.foreach_get("co", a)
        Mo = np.array(ob.matrix_world); out.append(a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3])
    return np.concatenate(out)


def mm(a, b): return float(np.linalg.norm(np.asarray(a) - np.asarray(b), axis=-1).max() * 1e3)


def upd(): bpy.context.view_layer.update()


def zero_pose(R):
    for p in R.ob.pose.bones:
        p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_axis_angle = (0, 0, 1, 0); p.scale = (1, 1, 1)
    upd()


def snap(R):
    return {p.name: (tuple(p.location), tuple(p.rotation_quaternion), tuple(p.rotation_euler), tuple(p.rotation_axis_angle), tuple(p.scale)) for p in R.ob.pose.bones}


def restore(R, s):
    for n, v in s.items():
        p = R.ob.pose.bones[n]; p.location, p.rotation_quaternion, p.rotation_euler, p.rotation_axis_angle, p.scale = v
    upd()


def r_key(pb, axis, deg):
    """what pressing R <axis> <deg> in the bone's local axes does: compose a turn onto the current rotation, Euler kept compatible"""
    m = Matrix.Rotation(math.radians(deg), 3, "XYZ"[axis])
    if pb.rotation_mode == 'QUATERNION': pb.rotation_quaternion = pb.rotation_quaternion @ m.to_quaternion()
    elif pb.rotation_mode == 'AXIS_ANGLE':
        q = Quaternion(pb.rotation_axis_angle[1:], pb.rotation_axis_angle[0]) @ m.to_quaternion(); a, ang = q.to_axis_angle(); pb.rotation_axis_angle = (ang, *a)
    else:
        e = pb.rotation_euler.to_matrix() @ m; pb.rotation_euler = e.to_euler(pb.rotation_mode, pb.rotation_euler)


def g_key(R, bone, world_vec):
    """what pressing G and moving the bone by a world vector does (location channel, bone's local axes)"""
    pb = R.ob.pose.bones[bone]; M = np.array(pb.matrix); B = np.array(pb.matrix_basis)
    base = M @ np.linalg.inv(B)
    Mw = np.array(R.ob.matrix_world)
    dl = np.linalg.inv(Mw[:3, :3] @ base[:3, :3]) @ np.asarray(world_vec, float)
    pb.location = Vector(np.array(pb.location) + dl); upd()


def drag(R, solver, dj, target, pinned, steps=40, pose=None, mode="fk", via=()):
    """one drag as a user does it: the pose is read from the rig at the press, smooth path (through the via points), release = write and settle"""
    if pose is None: pose = R.read_pose()[0]
    J0 = J(R)
    s = pp.DragSession(R, solver, mode, pinned=pinned).press(pose, dj)
    t = np.asarray(target, float); ms = []
    pts = [pose.P[dj].copy()] + [np.asarray(v, float) for v in via] + [t]
    for a_, b_ in zip(pts[:-1], pts[1:]):
        for k in range(1, steps + 1):
            a = k / steps; a = a * a * (3 - 2 * a); t0 = time.perf_counter(); s.move(a_ + a * (b_ - a_)); ms.append((time.perf_counter() - t0) * 1e3)
    puppet = s.pose.copy()
    fr = s.release(); J1 = J(R)
    return dict(miss=float(np.linalg.norm(J1[dj] - t) * 1e3), puppet_miss=float(np.linalg.norm(puppet.P[dj] - t) * 1e3),
                puppet_vs_rig=mm(J1, puppet.P), settled=bool(fr["settled"]), ms=float(np.mean(ms)), J0=J0, J1=J1, puppet=puppet)


def touch(R, solver, j, pinned):
    pose = R.read_pose()[0]
    s = pp.DragSession(R, solver, "fk", pinned=pinned).press(pose, j); s.move(pose.P[j].copy()); s.release()


def local_rots(R):
    """bone -> rotation of the bone relative to its parent (armature space matrices of the pose, normalised), read from the rig"""
    out = {}
    for pb in R.ob.pose.bones:
        M = np.array(pb.matrix)[:3, :3]; M = M / np.linalg.norm(M, axis=0)
        if pb.parent is not None:
            Pm = np.array(pb.parent.matrix)[:3, :3]; Pm = Pm / np.linalg.norm(Pm, axis=0); M = Pm.T @ M
        out[pb.name] = M
    return out


def bend_change(a, b):
    """degrees each bone turned relative to its parent between two local_rots() snapshots"""
    out = {}
    for n in a:
        Rr = a[n].T @ b[n]; c = (np.trace(Rr) - 1) / 2; out[n] = math.degrees(math.acos(max(-1.0, min(1.0, c))))
    return out


def chain_len(R, a, b):
    S = R.S; i = S.idx[b]; ia = S.idx[a]; tot = 0.0
    while i != ia:
        p = int(S.parent[i]); tot += float(np.linalg.norm(S.P0[i] - S.P0[p])); i = p
    return tot


def dump(path, obj):
    def conv(o):
        if isinstance(o, np.floating): return float(o)
        if isinstance(o, np.integer): return int(o)
        if isinstance(o, np.ndarray): return o.tolist()
        if isinstance(o, np.bool_): return bool(o)
        return str(o)
    with open(path, "w") as f: json.dump(obj, f, indent=1, default=conv)


def r3(x): return float(round(x, 3))
