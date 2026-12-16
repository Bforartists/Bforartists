"""pose_look.py - review of round 2: an ARTIST pose for pictures. Runs the operator itself (as a menu click, with an undo step), then turns the first bone of every
child chain (a limb) by --deg degrees about its own head: limbs that do not point down are raised toward world up (arms, wings, ears), limbs that point down kick
forward (-Y; legs). Saves results/look/<tag>/<mesh>.npz: rest and posed vertices (world), triangles, rest and posed bone segments, per-limb data.
Args: --code r1|r2|patched --names a,b --tag TAG [--deg 45] [--opts JSON operator options]"""
import sys, os, json, re, math
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
import numpy as np
import bpy
from mathutils import Vector, Matrix

a = rv.args()
mod = rv.use_code(a.get('code', 'r2'))
mod.register()
deg = float(a.get('deg', 45))
out = os.path.join(rv.REV, 'results', 'look', a['tag'])
os.makedirs(out, exist_ok=True)
NUM = re.compile(r'\.\d{3}')


def chain_key(n):
    return NUM.sub('', n)


def evaluated(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    V, F, off = [], [], 0
    for o in objs:
        ev = o.evaluated_get(dg); me = ev.to_mesh(); me.calc_loop_triangles()
        co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co)
        M = np.array(o.matrix_world)
        V.append(co.reshape(-1, 3).astype(np.float64) @ M[:3, :3].T + M[:3, 3])
        t = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('vertices', t)
        F.append(t.reshape(-1, 3) + off); off += len(me.vertices)
        ev.to_mesh_clear()
    return np.vstack(V), np.vstack(F)


def segs(arm, posed):
    M = arm.matrix_world
    res = []
    for pb in arm.pose.bones:
        b = pb.bone
        if posed:
            h, t = M @ pb.head, M @ pb.tail
        else:
            h, t = M @ b.head_local, M @ b.tail_local
        res.append([list(h), list(t)])
    return np.array(res)


for n in a['names'].split(','):
    s, objs = rv.open_mesh(n)
    rv.select(objs)
    r = bpy.ops.object.bfa_quick_rig_from_mesh('EXEC_DEFAULT', True, **json.loads(a.get('opts', '{}')))
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    V0, F = evaluated(objs)
    B0 = segs(arm, False)
    # first bone of every child chain: its chain name differs from its parent's; not the main chain's first bone (parent = the root stub) and not
    # the main chain's last bone 'head' (round 2 names it apart, it is not a limb)
    firsts = [b.name for b in arm.data.bones if b.parent is not None and chain_key(b.name) != chain_key(b.parent.name)
              and not (chain_key(b.parent.name).endswith('root') and chain_key(b.name).split('.')[-1] in ('spine', 'main'))
              and not chain_key(b.name).endswith('head')]
    skip = set(filter(None, a.get('skip', '').split(',')))       # chain names left unposed (to compare the same limbs between rigs whose chains differ)
    firsts = [x for x in firsts if chain_key(x) not in skip]
    up, fwd = Vector((0, 0, 1)), Vector((0, -1, 0))
    info = []
    for x in firsts:
        pb = arm.pose.bones[x]
        bb = arm.data.bones[x]
        d = (arm.matrix_world.to_3x3() @ (bb.tail_local - bb.head_local)).normalized()
        tgt = up if d.z > -0.7 else fwd
        ax = d.cross(tgt)
        if ax.length < 1e-6:
            continue
        ax.normalize()
        h = pb.head.copy()          # the CURRENT (posed) head in armature space: a parent chain may have been turned already (the rest head would detach the child)
        R = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, arm.matrix_world.to_3x3().inverted() @ ax) @ Matrix.Translation(-h)
        info.append(dict(bone=x, parent=bb.parent.name, connect=bb.use_connect, dir=list(d), target='up' if tgt is up else 'forward', head=list(arm.matrix_world @ h)))
        pb.matrix = R @ pb.matrix
        bpy.context.view_layer.update()
    Vp, _ = evaluated(objs)
    B1 = segs(arm, True)
    np.savez_compressed(os.path.join(out, n + '.npz'), V0=V0, Vp=Vp, F=F, B0=B0, B1=B1, names=np.array([pb.name for pb in arm.pose.bones]),
                        info=json.dumps(info), roles=json.dumps(sorted(set(chain_key(b.name) for b in arm.data.bones))))
    E = np.unique(np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1), axis=0)
    El = np.linalg.norm(V0[E[:, 0]] - V0[E[:, 1]], axis=1); Lp = np.linalg.norm(Vp[E[:, 0]] - Vp[E[:, 1]], axis=1)
    ok = El >= 0.1 * np.median(El)
    ratio = Lp[ok] / El[ok]
    print('LOOK %-18s %-8s bones %3d posed %2d stretch max %.2f p99.9 %.2f squash min %.2f chains %s' % (n, a.get('code'), len(arm.data.bones), len(info), ratio.max(), np.quantile(ratio, 0.999), ratio.min(),
          sorted(set(chain_key(b.name) for b in arm.data.bones))), flush=True)
