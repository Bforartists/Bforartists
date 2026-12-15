"""rv_duckwing.py - why do the duck's wings follow only partly? Args: --code orig|patched --weights AUTO|SMOOTH
Wing vertices = vertices whose nearest truth node lies on the truth wing chain beyond its first node (the wing proper).
For each wing chain of the rig, every bone of the chain in turn is rotated 30 degrees about its local X; "follow" = share of wing vertices that
move at least half of what a rigid rotation of the whole wing about the wing's truth base would give. Also prints where the chain's bones lie
relative to the truth wing base (distance along the truth wing direction, in wing lengths: < 0 = inside the body)."""
import sys, os, json, math
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
import numpy as np
import bpy
from mathutils import Matrix, Vector
a = rv.args()
code = a.get('code', 'orig'); rv.use_code(code)
from bfa_quick_rig import pipeline as PL, build as B
mode = a.get('weights', 'AUTO')
n = 'duck_rubber'
s, objs = rv.open_mesh(n); rv.select(objs)
o = PL.Options()
j = json.load(open(os.path.join(rv.REV, 'raw', code, '%s__%s_%.2f.json' % (n, o.shape, o.detail))))
R = PL.analyse(objs, o, cursor=(0, 0, 0), raw=(j['nodes'], j['edges'], j['info']))
arm = B.create_armature(bpy.context, R.bones, 'Rig')
if mode == 'AUTO':
    B.bind_automatic(bpy.context, objs, arm, R.bones)
else:
    B.bind_smooth(objs, arm, R.bones)
ob = objs[0]
def ev():
    dg = bpy.context.evaluated_depsgraph_get(); e = ob.evaluated_get(dg); me = e.to_mesh()
    co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); e.to_mesh_clear()
    M = np.array(ob.matrix_world); return co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
V0 = ev()
t = rv.truth(n); N = np.array(t['nodes'])
owner = -np.ones(len(N), int)
for ci, c in enumerate(t['chains']):
    for k, nd in enumerate(c['nodes']):
        if k > 0 or c.get('parent') is None:
            owner[nd] = ci
nn = np.argmin(np.linalg.norm(V0[:, None, :] - N[None, :, :3], axis=2), axis=1)
for wn in ('wing_L', 'wing_R'):
    ci = [i for i, c in enumerate(t['chains']) if c['name'] == wn][0]
    c = t['chains'][ci]
    base, tip = N[c['nodes'][0], :3], N[c['nodes'][-1], :3]
    Lw = np.linalg.norm(tip - base); u = (tip - base) / Lw
    wing = owner[nn] == ci
    # rig chain whose tip is nearest the truth tip
    tails = np.array([b['tail'] for b in R.bones])
    k_tip = int(np.argmin(np.linalg.norm(tails - tip, axis=1)))
    chain = R.bones[k_tip]['chain']
    cb = [i for i, b in enumerate(R.bones) if b['chain'] == chain and b.get('piece', 0) == R.bones[k_tip].get('piece', 0)]
    print('%s: %d wing vertices; rig chain %s, bones %s' % (wn, wing.sum(), chain, [R.bones[i]['name'] for i in cb]))
    for i in cb:
        b = R.bones[i]
        print('   bone %-14s head at %.2f, tail at %.2f wing lengths from the wing base (truth), radius %.4f' % (b['name'], (np.array(b['head']) - base) @ u / Lw, (np.array(b['tail']) - base) @ u / Lw, b['rh']))
    # weight share of wing vertices on the wing chain
    gnames = {R.bones[i]['name'] for i in cb}
    share = []
    for vi in np.where(wing)[0]:
        v = ob.data.vertices[int(vi)]
        tot = sum(g.weight for g in v.groups); on = sum(g.weight for g in v.groups if ob.vertex_groups[g.group].name in gnames)
        share.append(on / tot if tot > 0 else 0)
    share = np.array(share)
    d = (V0[wing] - base) @ u / Lw
    for lo, hi in ((-0.5, 0.25), (0.25, 0.5), (0.5, 0.75), (0.75, 1.2)):
        m = (d >= lo) & (d < hi)
        if m.any():
            print('   wing vertices at %.2f..%.2f wing lengths: %4d, mean weight on the wing chain %.2f' % (lo, hi, m.sum(), share[m].mean()))
    # rotate the whole wing chain (its first bone) and measure follow against a rigid rotation about the truth base
    pb = arm.pose.bones[R.bones[cb[0]]['name']]
    pb.rotation_mode = 'XYZ'; pb.rotation_euler = (math.radians(30), 0, 0); bpy.context.view_layer.update()
    Vp = ev(); pb.rotation_euler = (0, 0, 0); bpy.context.view_layer.update()
    ax = (arm.matrix_world.to_3x3() @ arm.data.bones[pb.name].matrix_local.to_3x3() @ Vector((1, 0, 0))).normalized()
    Rm = np.array(Matrix.Rotation(math.radians(30), 3, ax)); hb = np.array(arm.matrix_world @ arm.data.bones[pb.name].head_local)
    Ve = (Rm @ (V0 - hb).T).T + hb
    de, dp = Ve - V0, Vp - V0
    ne = np.linalg.norm(de, axis=1); use = wing & (ne > 1e-4)
    f = ((dp * de).sum(1) / np.maximum(ne ** 2, 1e-30))[use]
    print('   rotate the chain\'s first bone 30 deg: follow (>= half the rigid move) %.2f, mean fraction of the rigid move %.2f' % ((f >= 0.5).mean(), f.mean()))
