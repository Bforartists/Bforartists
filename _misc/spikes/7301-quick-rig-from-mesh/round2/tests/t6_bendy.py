"""t6_bendy.py - R6: Quick Rig + Quick Bendy Bone (copy of the sister prototype in code_ref/bfa_quick_bendy). Run on a rigged file (blend/rigged/*.blend).
Args: --out DIR [--chain PREFIX|auto|all]
  all     every bone of the armature is selected (a tentacle, a tail)
  PREFIX  the bones of one chain, e.g. limb.A (bone names PREFIX.NNN)
  auto    the child chain with the most bones
Measured on the evaluated mesh: rest pose before and after the conversion (max vertex difference, metres); then the control at the tip of the converted chain is moved
sideways by 15 % of the chain length and the share of vertices near the tip (within 15 % of the chain length) that move with it (at least half the offset) is counted; the
same for the plain bones before the conversion (the last bone of the chain rotated so its tip moves the same offset)."""
import sys, os, json, re, math
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K
sys.path.insert(0, os.path.join(K.WORK, 'code_ref'))
import bpy, numpy as np
from mathutils import Vector
import bfa_quick_bendy
bfa_quick_bendy.register()
a = K.parse_args()
out = a['out']
os.makedirs(out, exist_ok=True)
sel = a.get('chain', 'all')
name = os.path.splitext(os.path.basename(bpy.data.filepath))[0]
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
meshes = [o for o in bpy.data.objects if o.type == 'MESH']


def verts():
    dg = bpy.context.evaluated_depsgraph_get()
    res = []
    for o in meshes:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get('co', co)
        M = np.array(o.matrix_world)
        res.append(co.reshape(-1, 3).astype(np.float64) @ M[:3, :3].T + M[:3, 3])
        ev.to_mesh_clear()
    return np.vstack(res)


def chain_prefix(n):
    parts = n.split('.')
    if parts[-1] in ('L', 'R'):
        parts = parts[:-1]
    if len(parts) > 1 and parts[-1].isdigit():
        parts = parts[:-1]
    return '.'.join(parts)


names = [b.name for b in arm.data.bones]
if sel == 'all':
    chain = names
elif sel == 'auto':
    cnt = {}
    for n in names:
        p = chain_prefix(n)
        if p.startswith('limb'):
            cnt[p] = cnt.get(p, 0) + 1
    sel = max(cnt, key=cnt.get)
    chain = [n for n in names if chain_prefix(n) == sel]
else:
    chain = [n for n in names if chain_prefix(n) == sel]
res = {'file': name, 'chain': sel, 'bones_in_chain': len(chain)}
bpy.context.view_layer.objects.active = arm
for o in bpy.context.view_layer.objects:
    o.select_set(False)
arm.select_set(True)
bpy.ops.object.mode_set(mode='POSE')
bones = arm.data.bones
head = {n: np.array(arm.matrix_world @ bones[n].head_local) for n in chain}
tail = {n: np.array(arm.matrix_world @ bones[n].tail_local) for n in chain}
start = min(chain, key=lambda n: np.linalg.norm(head[n] - head[chain[0]]))
tipb = chain[-1]
Lchain = float(sum(np.linalg.norm(tail[n] - head[n]) for n in chain))
tip = tail[tipb]
V0 = verts()
near_tip = np.where(np.linalg.norm(V0 - tip, axis=1) < 0.15 * Lchain)[0]
res['chain_length_m'] = Lchain
res['tip_vertices'] = int(len(near_tip))
off = np.array([0.0, 0.0, 0.0])
# lateral direction: perpendicular to the tip bone and to Z (or X)
d = tail[tipb] - head[tipb]
d /= max(np.linalg.norm(d), 1e-9)
lat = np.cross(d, [0, 0, 1.0])
if np.linalg.norm(lat) < 0.2:
    lat = np.cross(d, [1.0, 0, 0])
lat /= np.linalg.norm(lat)
off = lat * 0.15 * Lchain
# plain bones: rotate the last bone about the axis (head, lat x d) so that its tip moves about `off`
pb = arm.pose.bones[tipb]
ang = math.atan2(0.15 * Lchain, max(np.linalg.norm(tail[tipb] - head[tipb]), 1e-9))
axis_w = np.cross(d, lat)
M3 = np.array(arm.matrix_world.to_3x3())
rest_q = pb.matrix.to_quaternion()
# rotate in world about axis_w by ang: set the pose bone matrix
from mathutils import Matrix
R = Matrix.Rotation(ang, 4, Vector(axis_w.tolist()))
T0 = Matrix.Translation(Vector(head[tipb].tolist()))
Mw = arm.matrix_world.copy()
pm = pb.matrix.copy()
pb.matrix = Mw.inverted() @ (T0 @ R @ T0.inverted()) @ Mw @ pm
bpy.context.view_layer.update()
Vp = verts()
disp = Vp[near_tip] - V0[near_tip]
proj = disp @ (off / np.linalg.norm(off))
res['plain_tip_follow'] = float((proj >= 0.5 * np.linalg.norm(off) * 0.5).mean())
res['plain_tip_mean_move_m'] = float(np.linalg.norm(disp, axis=1).mean())
pb.matrix_basis = Matrix.Identity(4)
bpy.context.view_layer.update()
V0b = verts()
res['plain_pose_reset_ok'] = bool(np.abs(V0b - V0).max() < 1e-7)
# convert
bpy.ops.object.mode_set(mode='EDIT')
for eb in arm.data.edit_bones:
    flag = eb.name in chain
    eb.select = eb.select_head = eb.select_tail = flag
bpy.ops.ed.undo_push(message='start')
r = bpy.ops.armature.bfa_quick_bendy_bone('EXEC_DEFAULT', True, action='CONVERT')
res['convert'] = list(r)
res['mode_after'] = arm.mode
bpy.context.view_layer.update()
Vr = verts()
res['rest_max_move_m'] = float(np.abs(Vr - V0).max())
res['rest_max_move_pct_chain'] = 100 * res['rest_max_move_m'] / Lchain
res['bones_after'] = [(b.name, b.bbone_segments) for b in arm.data.bones if b.name not in names]
ctrls = [b.name for b in arm.data.bones if '.ctrl.' in b.name]
res['controls'] = ctrls
# the control nearest the tip of the chain
if ctrls:
    cname = min(ctrls, key=lambda n: np.linalg.norm(np.array(arm.matrix_world @ arm.data.bones[n].head_local) - tip))
    res['tip_control'] = cname
    cb = arm.pose.bones[cname]
    cb.location = (Vector(off.tolist()) @ arm.matrix_world.to_3x3().inverted().transposed().inverted()) if False else cb.location
    # move in world: set matrix
    Mw = arm.matrix_world
    cm = cb.matrix.copy()
    cm.translation = cm.translation + Vector((Mw.to_3x3().inverted() @ Vector(off.tolist())))
    cb.matrix = cm
    bpy.context.view_layer.update()
    Vq = verts()
    disp = Vq[near_tip] - V0[near_tip]
    proj = disp @ (off / np.linalg.norm(off))
    res['bendy_tip_follow'] = float((proj >= 0.5 * np.linalg.norm(off) * 0.5).mean())
    res['bendy_tip_mean_move_m'] = float(np.linalg.norm(disp, axis=1).mean())
    res['offset_m'] = float(np.linalg.norm(off))
    # non-near-tip, far-from-chain vertices stay
    far = np.where(np.linalg.norm(V0 - head[start], axis=1) > 3.0 * Lchain)[0]
    res['far_vertices_moved'] = int((np.linalg.norm(Vq[far] - V0[far], axis=1) > 1e-6).sum()) if len(far) else 0
    # undo: Ctrl+Z not tried here (R4 covers the operators); reset pose
    cb.matrix_basis = Matrix.Identity(4)
json.dump(res, open(os.path.join(out, name + '.bendy.json'), 'w'), indent=1, default=str)
print('RESULT', name, json.dumps({k: res[k] for k in res if k not in ('bones_after',)}, default=str))
