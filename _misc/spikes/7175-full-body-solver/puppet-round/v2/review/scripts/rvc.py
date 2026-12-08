"""Review helpers (independent of the tester's measuring code). The frozen puppet code is imported from review/frozen
(a byte copy of v2/code, hashes checked) only as the thing under test."""
import os, sys, json, math, time
import numpy as np
import bpy
RV = "<work>/v2/review"
FROZEN = RV + "/" + os.environ.get("REVIEW_CODE", "frozen")
for p in (FROZEN, FROZEN + "/solver"):
    if p not in sys.path: sys.path.insert(0, p)
import puppet as pp
from solve_gen import PuppetSolver, Reference
from skel_gen import Pose

MAP = os.environ.get("REVIEW_MAP") or (FROZEN + "/maps/rigify__biped_light.json")
OUT = RV + "/out"


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def rig():
    return pp.Rig(MAP, RV + "/tmp")


def dump(name, obj):
    pp.dumpj(os.path.join(OUT, name), obj)


# ---- my own measures of the rig -------------------------------------------------------------
def def_points(R):
    """world head and tail of every deform bone (m), my own read, not joint_world"""
    ob = R.ob; Mw = np.array(ob.matrix_world)
    pts = []
    for pb in ob.pose.bones:
        if not ob.data.bones[pb.name].use_deform: continue
        for v in (pb.head, pb.tail):
            pts.append(Mw[:3, :3] @ np.array(v) + Mw[:3, 3])
    return np.array(pts)


def mesh_points(R, name=None):
    name = name or R.map["meshes"][0]
    ob = bpy.data.objects[name]; dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg)
    n = len(ev.data.vertices); a = np.empty(n * 3, np.float32); ev.data.vertices.foreach_get("co", a)
    Mo = np.array(ob.matrix_world)
    return a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3]


def maxd(a, b): return float(np.linalg.norm(a - b, axis=1).max() * 1e3)


# ---- full pose snapshot (every pose bone channel + every custom prop of pose bones) ---------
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


def set_rot(R, name, axis, deg):
    """rotate a control by deg about its own local axis ('X','Y','Z'), composed with what it has"""
    from mathutils import Matrix
    p = R.ob.pose.bones[name]
    m = Matrix.Rotation(math.radians(deg), 4, axis)
    if p.rotation_mode == 'QUATERNION':
        p.rotation_quaternion = p.rotation_quaternion @ m.to_quaternion()
    elif p.rotation_mode == 'AXIS_ANGLE':
        q = p.rotation_quaternion  # unused
        raise RuntimeError("axis angle not expected")
    else:
        e = p.rotation_euler.to_matrix() @ m.to_3x3(); p.rotation_euler = e.to_euler(p.rotation_mode)


def apply_pose(R, spec):
    """spec: list of (control, axis, deg) or (control, 'loc', (x,y,z)) applied to the current channels"""
    for c, a, v in spec:
        if a == "loc":
            R.ob.pose.bones[c].location = tuple(np.array(R.ob.pose.bones[c].location) + np.array(v))
        else: set_rot(R, c, a, v)
    bpy.context.view_layer.update()


def zero_drag(R, solver, mode, joint_idx, pose=None, magnet=None):
    """the tool's path for a zero-length drag: pose from the rig, press on joint, one move to where the joint is, release (fit).
    returns the puppet pose and the session"""
    if pose is None: pose = R.read_pose()[0]
    sess = pp.DragSession(R, solver, mode).press(pose.copy(), joint_idx)
    sess.move(pose.P[joint_idx].copy())
    sess.write_step()
    sess.release()
    return sess
