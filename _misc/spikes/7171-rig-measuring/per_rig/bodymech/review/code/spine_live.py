"""Reviewer probe (inside Blender): who rotates DEF-spine.001/.002/.003 and how much.  -- <rigkey> <out json>
For each control and local axis, both signs, steps 0.05 and 0.3 rad: rotate, evaluate, record for every DEF-spine bone the rotation (armature space,
axis-angle vector), ratio |rot| / step, pivot = distance of the bone head from the rotation axis (|dhead| / (2 sin(ang/2))), and how many of the
deform bones moved. Also combined rotations (hips + chest together) and the linear map (Jacobian at 0.05) for a least-squares fit test."""
import bpy, sys, os, json, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import rigload, numpy as np
from mathutils import Quaternion, Vector

a = rigload.args(); key, outp = a[0], a[1]
rigload.open_rig(key)
rig = rigload.find_armature(rigload.RIGS[key].get("arm")); bpy.context.view_layer.objects.active = rig
vl = bpy.context.view_layer
SP = ["DEF-spine", "DEF-spine.001", "DEF-spine.002", "DEF-spine.003", "DEF-spine.004", "DEF-spine.005", "DEF-spine.006"]
DEF = [b.name for b in rig.data.bones if b.use_deform]
CT = ["torso", "hips", "chest", "neck", "head", "tweak_spine", "tweak_spine.001", "tweak_spine.002", "tweak_spine.003", "tweak_spine.004", "tweak_spine.005", "root"]
CT = [c for c in CT if c in rig.pose.bones]

def state():
    vl.update(); ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return {n: ev.pose.bones[n].matrix.copy() for n in DEF}

def rvec(Ma, Mb):
    q = (Ma.to_3x3().normalized() @ Mb.to_3x3().normalized().transposed()).to_quaternion()
    if q.w < 0: q = -q
    ax, an = q.to_axis_angle(); return np.array(ax) * an

def resp(S0, S1, step):
    out = {}
    for n in SP:
        rv = rvec(S1[n], S0[n]); ang = float(np.linalg.norm(rv)); dh = float((S1[n].translation - S0[n].translation).length)
        piv = dh / (2 * math.sin(ang / 2)) if ang > 1e-6 else None
        out[n] = dict(ratio=round(ang / abs(step), 4), pivot=None if piv is None else round(piv, 4), rv=[round(float(x), 5) for x in rv])
    nm = sum(1 for n in DEF if (S1[n].translation - S0[n].translation).length > 1e-4 or np.linalg.norm(rvec(S1[n], S0[n])) > 1e-4)
    return out, nm

def setrot(p, axis, ang):
    q = Quaternion(Vector([1.0 if j == axis else 0.0 for j in range(3)]), ang)
    if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = Quaternion(p.rotation_quaternion) @ q
    else:
        e0 = p.rotation_euler; p.rotation_euler = (e0.to_matrix() @ q.to_matrix()).to_euler(e0.order, e0)
def save(p): return (tuple(p.rotation_quaternion), tuple(p.rotation_euler))
def load(p, s): p.rotation_quaternion = s[0]; p.rotation_euler = s[1]

S0 = state()
res = dict(single=[], combo=[], jac={})
for c in CT:
    p = rig.pose.bones[c]; assert p.rotation_mode in ('QUATERNION', 'XYZ', 'XZY', 'YXZ', 'YZX', 'ZXY', 'ZYX'), (c, p.rotation_mode)
    q0 = save(p)
    for axis in range(3):
        if p.lock_rotation[axis]: continue
        for step in (0.05, -0.05, 0.3, -0.3):
            setrot(p, axis, step); S1 = state(); r, nm = resp(S0, S1, step); load(p, q0)
            res["single"].append(dict(ctrl=c, axis=axis, step=step, nmoved=nm, bones=r))
        # jacobian column (armature-space rotation vectors of the spine bones per rad)
        setrot(p, axis, 0.01); S1 = state(); load(p, q0)
        res["jac"]["%s:%d" % (c, axis)] = [[float(x) for x in rvec(S1[n], S0[n]) / 0.01] for n in SP]
# combined: hips and chest by the same local rotation
for axis in range(3):
    for step in (0.05, 0.3):
        ph, pc = rig.pose.bones["hips"], rig.pose.bones["chest"]; qh, qc = tuple(ph.rotation_quaternion), tuple(pc.rotation_quaternion)
        setrot(ph, axis, step); setrot(pc, axis, step); S1 = state(); r, nm = resp(S0, S1, step); ph.rotation_quaternion = qh; pc.rotation_quaternion = qc
        res["combo"].append(dict(ctrl="hips+chest", axis=axis, step=step, nmoved=nm, bones=r))
# local axes of hips / chest / torso in armature space (to compare the 'same' local axis)
res["axes"] = {c: [[float(x) for x in rig.pose.bones[c].matrix.to_3x3().normalized().col[i]] for i in range(3)] for c in CT}
res["ndef"] = len(DEF)
json.dump(res, open(outp, "w"), indent=1)
print("DONE")
