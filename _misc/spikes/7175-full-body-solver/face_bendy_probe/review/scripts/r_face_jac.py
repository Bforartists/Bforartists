"""REVIEW (own code): which Rigify control really drives each face joint of the hand map, and how.
For every control (bone with a custom shape) apply a small rotation about each local axis and a small move along each, and record how far each face joint
(the map's read bone head/tail) moves. Also the pivot check: for the mapped control, rotate it 10 deg and compare the joint move with a rotation about the
control's head vs about the joint's parent joint (what the puppet assumes). bforartists -b rigify_human_face.blend --python r_face_jac.py -- <out.json>"""
import bpy, sys, json, math
import numpy as np
from mathutils import Quaternion, Vector, Matrix
OUT = sys.argv[sys.argv.index("--") + 1]
ob = bpy.data.objects["RIGIFY HUMAN FACE"]; pb = ob.pose.bones; vl = bpy.context.view_layer
m = json.load(open((__import__("os").environ.get("PUPPET_WORK", ".") + "/face_bendy_probe/maps/human_face_hand.json")))
FACE = ["jaw", "jaw_tip", "tongue", "tongue1", "tongue2", "tongue_tip", "lip_L", "lip_L_tip", "brow_L", "brow_L_tip", "ear_L", "ear_L_tip", "eye_L", "eye_L_tip", "head", "head_end"]
J = m["joints"]
def jpos():
    Mw = np.array(ob.matrix_world); out = {}
    for n in FACE:
        e = J[n]; b = pb[e.get("read", e["bone"])]; h = np.array(b.head if e["end"] == "head" else b.tail); out[n] = Mw[:3, :3] @ h + Mw[:3, 3]
    return out
for p in pb:
    p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.scale = (1, 1, 1)
vl.update(); P0 = jpos()
ctrls = [p.name for p in pb if p.custom_shape is not None and not p.name.startswith(("MCH", "ORG", "DEF"))]
ANG = math.radians(10); D = 0.01
res = {}
for c in ctrls:
    p = pb[c]; mode = p.rotation_mode; eff = {}
    for k in range(6):
        if k < 3:
            ax = [0, 0, 0]; ax[k] = 1; q = Quaternion(ax, ANG)
            if mode == 'QUATERNION': p.rotation_quaternion = q
            elif mode == 'AXIS_ANGLE': p.rotation_axis_angle = (ANG, *ax)
            else: p.rotation_euler = q.to_euler(mode)
        else:
            l = [0, 0, 0]; l[k - 3] = D; p.location = l
        vl.update(); P1 = jpos()
        for n in FACE:
            d = float(np.linalg.norm(P1[n] - P0[n]) * 1e3)
            if d > 0.05: eff.setdefault(n, [0.0] * 6)[k] = round(d, 2)
        p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_axis_angle = (0, 0, 1, 0)
    if eff: res[c] = eff
vl.update()
# per joint: controls ranked by largest effect (rotation 10 deg = cols 0..2 in mm, move 10 mm = cols 3..5 in mm)
by_joint = {}
for n in FACE:
    rows = [(c, e[n]) for c, e in res.items() if n in e]
    rows.sort(key=lambda r: -max(r[1]))
    by_joint[n] = rows[:12]
# mapped control: pivot check. Puppet: joint rotates about its own position (ball joint at the DEF head), tip follows. Rig: control rotates about its head.
piv = {}
for jn, e in m["fk"].items():
    if jn not in FACE: continue
    c = e["control"]; tipn = [k for k, v in J.items() if v.get("parent") == jn and v.get("kind") == "tip"] or [k for k, v in J.items() if v.get("parent") == jn]
    if not tipn: continue
    tipn = tipn[0]
    if tipn not in FACE: continue
    Mw = np.array(ob.matrix_world); ch = Mw[:3, :3] @ np.array(pb[c].head) + Mw[:3, 3]
    rows = {}
    for k in range(3):
        ax = [0, 0, 0]; ax[k] = 1; pbc = pb[c]; pbc.rotation_quaternion = Quaternion(ax, ANG); vl.update(); P1 = jpos(); pbc.rotation_quaternion = (1, 0, 0, 0); vl.update()
        # rotation axis in world: control's matrix axis k
        Mc = np.array(pbc.matrix); axw = Mw[:3, :3] @ (Mc[:3, :3] @ np.eye(3)[k]); axw /= np.linalg.norm(axw)
        Rw = np.array(Matrix.Rotation(ANG, 3, Vector(axw)))
        exp_about_ctrl = ch + Rw @ (P0[tipn] - ch); exp_about_joint = P0[jn] + Rw @ (P0[tipn] - P0[jn])
        rows["axis%d" % k] = dict(tip_moved_mm=round(float(np.linalg.norm(P1[tipn] - P0[tipn]) * 1e3), 2), joint_moved_mm=round(float(np.linalg.norm(P1[jn] - P0[jn]) * 1e3), 2),
                                  tip_vs_rot_about_control_head_mm=round(float(np.linalg.norm(P1[tipn] - exp_about_ctrl) * 1e3), 2), tip_vs_rot_about_joint_mm=round(float(np.linalg.norm(P1[tipn] - exp_about_joint) * 1e3), 2),
                                  rigid_rot_about_joint_tip_move_mm=round(float(np.linalg.norm(exp_about_joint - P0[tipn]) * 1e3), 2))
    piv[jn] = dict(control=c, tip=tipn, control_head=[round(float(x), 4) for x in ch], joint_pos=[round(float(x), 4) for x in P0[jn]], control_head_to_joint_mm=round(float(np.linalg.norm(ch - P0[jn]) * 1e3), 1), rows=rows)
# constraints of the read bones and their targets (one level), and the parents
cons = {}
for n in FACE:
    b = J[n].get("read", J[n]["bone"])
    cons[n] = dict(bone=b, parent=pb[b].parent.name if pb[b].parent else None, cons=[(k.type, getattr(k, "subtarget", ""), round(k.influence, 3), getattr(k, "owner_space", ""), getattr(k, "mix_mode", "")) for k in pb[b].constraints])
json.dump(dict(by_joint=by_joint, pivot=piv, cons=cons, n_ctrls=len(ctrls)), open(OUT, "w"), indent=1)
print("DONE", len(ctrls))
