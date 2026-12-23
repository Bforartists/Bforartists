"""Shared helpers of the review of the #7179 guess round: own measuring, not the builder's.
It must never save a .blend or write outside the review folder."""
import os, sys, math
import bpy
from mathutils import Matrix, Vector
sys.path.insert(0, os.environ["RV_CODE"])
sys.dont_write_bytecode = True
import rig_guess, bfa_rig_ops
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_rig():
    rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE' and not o.name.startswith(("META", "CMETA"))]
    rig = max(rigs, key=lambda o: len(o.data.bones))
    bpy.context.view_layer.objects.active = rig
    rig.hide_set(False); rig.select_set(True)
    return rig


def upd(rig):
    rig.update_tag(); bpy.context.view_layer.update()


def skinned(rig):
    return [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)]


def bones_state(rig):
    upd(rig)
    return {b.name: rig.pose.bones[b.name].matrix.copy() for b in rig.data.bones if b.use_deform}


def mesh_state(rig):
    """world positions of every deformed mesh point: what the artist sees, independent of any bone bookkeeping"""
    import numpy as np
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for o in skinned(rig):
        ev = o.evaluated_get(dg); me = ev.data
        a = np.empty(len(me.vertices) * 3, 'f'); me.vertices.foreach_get("co", a)
        a = a.reshape(-1, 3); m = np.array(ev.matrix_world)
        out[o.name] = a @ m[:3, :3].T + m[:3, 3]
    return out


def bone_diff(a, b, rig):
    mm = deg = 0; worst = ""
    for n in a:
        L = rig.data.bones[n].length
        tip = Vector((0, L, 0))
        d = max((a[n].translation - b[n].translation).length, (a[n] @ tip - b[n] @ tip).length) * 1000
        q = a[n].to_quaternion().rotation_difference(b[n].to_quaternion()).angle
        deg = max(deg, math.degrees(min(q, 2 * math.pi - q)))
        if d > mm: mm, worst = d, n
    return mm, deg, worst


def mesh_diff(a, b):
    import numpy as np
    return max([float(np.linalg.norm(a[k] - b[k], axis=1).max()) * 1000 for k in a] or [0.0])


def channels(rig):
    """every raw channel and custom property of the rig, exactly as stored"""
    out = {}
    for p in rig.pose.bones:
        for c in ("location", "scale", "rotation_quaternion", "rotation_euler", "rotation_axis_angle"):
            out[p.name, c] = tuple(getattr(p, c))
        for k in p.keys():
            if isinstance(p[k], (int, float, str)): out[p.name, "[%s]" % k] = p[k]
        for c in p.constraints:
            out[p.name, "mute " + c.name] = c.mute
    return out


def changed(a, b, tol=1e-4):
    out = []
    for k in a:
        x, y = a[k], b.get(k)
        if x == y: continue
        if isinstance(x, tuple) and max(abs(i - j) for i, j in zip(x, y)) <= tol: continue
        if isinstance(x, float) and abs(x - y) <= tol: continue
        out.append(k)
    return out


def setm(rig, name, M):
    p = rig.pose.bones[name]
    upd(rig)
    A = p.matrix @ p.matrix_basis.inverted_safe()
    p.matrix_basis = A.inverted_safe() @ M
    upd(rig)


def turn(rig, name, axis, deg, about=None):
    upd(rig); p = rig.pose.bones[name]; M = p.matrix.copy()
    h = M.translation.copy() if about is None else about
    setm(rig, name, Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-h) @ M)


def shift(rig, name, v):
    upd(rig); p = rig.pose.bones[name]; M = p.matrix.copy()
    M.translation += v          # rough is fine: poses only have to be varied, not exact
    setm(rig, name, M)


def switch(rig, limb, value):
    p = rig.pose.bones[limb["switch_bone"]]
    p[limb["switch_prop"]] = type(p[limb["switch_prop"]])(value); upd(rig)


BODY = {"rigify": ("root", "torso", "chest", "shoulder.%s"), "arp": ("c_traj", "c_root_master.x", "c_spine_02.x", "c_shoulder.%s"),
        "cloudrig": ("root", "TORSO-Spine", "FK-Chest", "FK-Shoulder.%s"), "mixamo": ("Ctrl_Master", "Ctrl_Hips", "Ctrl_Spine2", "Ctrl_Shoulder_%s")}


def pose_body(rig, engine, side):
    """root moved and turned, torso shifted and leaned, chest twisted, shoulder raised"""
    root, torso, chest, sh = BODY[engine]
    s = {"left": "Left", "right": "Right"}[side] if engine == "mixamo" else {"left": "L", "right": "R"}[side]
    s = s.lower() if engine == "arp" else s
    pb, done = rig.pose.bones, []
    for n, act in ((root, 0), (torso, 1), (chest, 2), (sh % s, 3)):
        if n not in pb: continue
        done.append(n)
        if act == 0: turn(rig, n, Vector((0, 0, 1)), 40); shift(rig, n, Vector((0.4, -0.7, 0)))
        if act == 1: shift(rig, n, Vector((0.05, 0.05, -0.08))); turn(rig, n, Vector((1, 0, 0)), 15)
        if act == 2: turn(rig, n, Vector((0, 0, 1)), 20)
        if act == 3: turn(rig, n, Vector((0, 1, 0)), -20 if side == "left" else 20)
    return done
