"""E1: what each body control does to each spine-region deform bone, in FK (Spine_ik 0) and the stored IK state (Spine_ik 1).
Own measurement, no kit code. Each control turned 0.2 rad (and 0.5 rad) about each local axis, alone, from the zeroed pose.
For each deform bone: rotation vector of its world matrix change, expressed in the control's own rest axes (so ratio x/y/z = gain
per control axis), and the head displacement of the bone (mm)."""
import bpy, json, math, sys
import numpy as np
from mathutils import Matrix
out_path = sys.argv[sys.argv.index("--") + 1]
ob = bpy.data.objects['CLOUD RIG BIPED Light']; pb = ob.pose.bones; vl = bpy.context.view_layer
DEF = ['DEF-Hips', 'DEF-Spine', 'DEF-Chest', 'DEF-Neck', 'DEF-Head', 'DEF-Shoulder.L', 'DEF-UpperArm_1.L', 'DEF-Thigh_1.L', 'DEF-Foot.L']
CTRL = ['TORSO-Spine', 'HIP-Spine', 'HipsLower-Spine', 'FK-Hips', 'FK-Spine', 'FK-Chest', 'CHST-Spine', 'IK-Spine', 'IK-Chest', 'IK-Chest1', 'FK-Neck', 'root']
props0 = {k: pb['Properties'][k] for k in pb['Properties'].keys() if isinstance(pb['Properties'][k], (int, float))}
def zero():
    for p in pb:
        p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.scale = (1, 1, 1)
def state():
    vl.update(); s = {}
    for n in DEF:
        M = np.array(ob.matrix_world @ pb[n].matrix); R3 = M[:3, :3] / np.linalg.norm(M[:3, :3], axis=0)
        s[n] = (R3, M[:3, 3].copy())
    return s
def rotvec(Rd):
    q = Matrix(Rd.tolist()).to_quaternion(); ax, an = q.to_axis_angle(); return np.array(ax) * an
res = dict(bone_info={}, rows=[])
for n in CTRL + DEF:
    b = ob.data.bones[n]
    res['bone_info'][n] = dict(parent=b.parent.name if b.parent else None, head=[round(v, 4) for v in b.head_local], tail=[round(v, 4) for v in b.tail_local],
                               hide=b.hide, collections=[(c.name, c.is_visible) for c in b.collections], cons=[(c.type, c.name, round(c.influence, 3)) for c in pb[n].constraints])
for sp in (0.0, 1.0):
    for c in CTRL:
        Rc = np.array((ob.matrix_world @ ob.data.bones[c].matrix_local).to_3x3())   # control rest axes (world)
        for ax in range(3):
            for amt in (0.2, 0.5):
                zero(); pb['Properties']['Spine_ik'] = sp
                for k in ('ik_left_arm', 'ik_right_arm', 'ik_left_leg', 'ik_right_leg'): pb['Properties'][k] = 0.0
                s0 = state()
                e = [0, 0, 0]; e[ax] = amt; pb[c].rotation_euler = e; s1 = state()
                row = dict(spine_ik=sp, control=c, axis='XYZ'[ax], rad=amt, bones={})
                for n in DEF:
                    Rd = s1[n][0] @ s0[n][0].T; rv = rotvec(Rd); loc = Rc.T @ rv / amt
                    row['bones'][n] = dict(ratio=[round(float(v), 3) for v in loc], angle_deg=round(math.degrees(np.linalg.norm(rv)), 2), head_mm=round(float(np.linalg.norm(s1[n][1] - s0[n][1]) * 1e3), 1))
                res['rows'].append(row)
zero()
for k, v in props0.items(): pb['Properties'][k] = v
vl.update()
json.dump(res, open(out_path, 'w'), indent=1)
# print compact table for the 0.2 rad rows
for r in res['rows']:
    if r['rad'] != 0.2: continue
    s = ' | '.join('%s %s' % (n.replace('DEF-', ''), r['bones'][n]['ratio']) for n in DEF[:6] if r['bones'][n]['angle_deg'] > 0.05 or r['bones'][n]['head_mm'] > 0.5)
    print('SPINEIK=%d %-16s %s: %s' % (r['spine_ik'], r['control'], r['axis'], s))
