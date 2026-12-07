"""Live audit inside Blender (read-only: the file is never saved, every pose change is restored).
For each joint: rotate the truth control and the frozen / v2 measured control by 0.30 rad about their first open axis, in the rig's default state and in FK mode (the four ikfk_switch props flipped),
and record what the joint's deform bone does (angle, pivot offset) and how many deform bones move."""
import bpy, sys, os, json, numpy as np
from mathutils import Matrix, Quaternion, Vector
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rigload
rigload.open_rig("cartoon"); rig = rigload.find_armature(None)
bpy.context.view_layer.objects.active = rig
R = "D:/bfa_spikes_work/7171-measure/per_rig/cartoon/results/"
rows = json.load(open(R + "audit_lists.json"))
pb = rig.pose.bones
deform = [p.name for p in pb if p.bone.use_deform]
ANG = 0.30
def evalM():
    bpy.context.view_layer.update()
    ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return {n: np.array(ev.pose.bones[n].matrix) for n in deform}
def setfk(on):
    for n in ("hand_ik.L", "hand_ik.R", "foot_ik.L", "foot_ik.R"):
        pb[n]["ikfk_switch"] = 0.0 if on else 1.0
    rig.update_tag()
def rot_ctrl(name, axis):
    p = pb[name]; s = (tuple(p.rotation_quaternion), tuple(p.rotation_euler))
    qd = Quaternion(Vector([1.0 if j == axis else 0 for j in range(3)]), ANG)
    if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = Quaternion(p.rotation_quaternion) @ qd
    else:
        from mathutils import Euler
        e0 = p.rotation_euler; Rm = e0.to_matrix() @ Matrix.Rotation(ANG, 3, 'XYZ'[axis]); p.rotation_euler = Rm.to_euler(e0.order, e0)
    return s
def restore(name, s):
    p = pb[name]; p.rotation_quaternion = s[0]; p.rotation_euler = s[1]
def angle(Ma, Mb):
    Ra = Ma[:3, :3] / np.linalg.norm(Ma[:3, :3], axis=0); Rb = Mb[:3, :3] / np.linalg.norm(Mb[:3, :3], axis=0)
    Rd = Ra @ Rb.T; c = (np.trace(Rd) - 1) / 2; return float(np.arccos(np.clip(c, -1, 1)))
def test(ctrl, bone, fk):
    p = pb[ctrl]
    axes = [i for i in range(3) if not p.lock_rotation[i]]
    if not axes: return dict(ctrl=ctrl, error="no open rotation axis")
    setfk(fk); M0 = evalM()
    best = None
    out = []
    for ax in axes:
        s = rot_ctrl(ctrl, ax); M1 = evalM(); restore(ctrl, s)
        moved = [n for n in deform if np.abs(M1[n] - M0[n]).max() > 1e-5]
        a = angle(M1[bone], M0[bone]); disp = float(np.linalg.norm(M1[bone][:3, 3] - M0[bone][:3, 3]))
        out.append(dict(axis=ax, joint_angle=round(a, 3), joint_head_shift=round(disp, 4), n_moved=len(moved), moved=moved))
    setfk(False); evalM()
    return dict(ctrl=ctrl, fk_mode=fk, per_axis=out)
res = []
for r in rows:
    if r["truth"] is None: continue
    bone = r["bone"]; cs = []
    for tag, c in (("truth", r["truth"]), ("frozen", r["F_best"]), ("v2", r["V2_best"])):
        if c and c not in [x[1] for x in cs]: cs.append((tag, c))
        elif c: cs = [(x[0] + "+" + tag if x[1] == c else x[0], x[1]) for x in cs]
    entry = dict(joint=r["joint"], bone=bone, tests=[])
    for tag, c in cs:
        for fk in (False, True):
            t = test(c, bone, fk); t["role"] = tag; entry["tests"].append(t)
    res.append(entry)
setfk(False)
json.dump(res, open(R + "audit_live.json", "w"), indent=1)
print("AUDIT DONE", len(res))
