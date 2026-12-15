"""t5_puppet.py - R5: what the Puppet Pose prototype (a copy of its code in code_ref/puppet_code) makes of a Quick Rig, headless.
Args: --blend <rigged file> --out DIR [--priority 1]
1. automap.auto_map(armature, meshes): the map the generic launch form (-Map auto) uses. Reported: joints in the map, classes (root, spine, neck, head, limb, tail),
   chest, branches and their class, default pins, size.
2. Core.setup(map): does the solver accept the rig (joints in the solver, ready)?
3. a drag test: for up to 4 end joints (tips), drag the tip by 25 % of the shape size (up and forward, 20 smooth moves, then rest like the window timer);
   measured: the tip's miss from the target (mm and % of size), the largest joint-to-joint length change of the solved skeleton, the largest edge stretch of the mesh
   (evaluated after the solved pose is written to the rig), then the pose is reset."""
import sys, os, json, math, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.normpath(os.path.join(HERE, '..'))
PUP = os.path.join(WORK, 'code_ref', 'puppet_code')
sys.path.insert(0, PUP)
import numpy as np
import bpy
import automap
import puppet_window as PW

a = {}
argv = sys.argv[sys.argv.index('--') + 1:]
for i in range(0, len(argv), 2):
    a[argv[i].lstrip('-')] = argv[i + 1]
out = a['out']
os.makedirs(out, exist_ok=True)
name = os.path.splitext(os.path.basename(bpy.data.filepath))[0]
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
res = {'file': name, 'bones': len(arm.data.bones), 'deform_bones': sum(1 for b in arm.data.bones if b.use_deform)}
m = automap.auto_map(arm, meshes, name)
mp = os.path.join(out, name + '.map.json')
json.dump(m, open(mp, 'w'), indent=1, default=str)
A2 = m['_auto2']
res['map_joints'] = len(m['joints'])
res['chest'] = A2['chest']
res['hind_carrier'] = A2['hind_carrier']
res['path_len'] = len(A2['path'])
res['neck'] = A2['neck']
res['head'] = A2['head']
res['branches'] = [(s, c[0], len(c), cl) for s, c, cl in A2['branches']]
res['branch_classes'] = {k: sum(1 for b in A2['branches'] if b[2] == k) for k in ('limb', 'tail', 'free')}
res['classes'] = {k: len([n for n, v in A2['classes'].items() if v == k]) for k in set(A2['classes'].values())}
res['default_pins'] = m['pins']['default']
res['guesses'] = [(g['item'], str(g['what'])[:160]) for g in m['_guesses']]
TMP = os.environ.get('TEMP', out)
C = PW.CORE
try:
    C.setup(mp, TMP, mode='keep', solver='PUPPET')
    R = C.R
    S = R.S
    res['solver_joints'] = int(S.N)
    res['core_ready'] = bool(C.ready)
except Exception as e:
    import traceback
    res['setup_error'] = repr(e)
    res['setup_trace'] = traceback.format_exc()[-1500:]
    json.dump(res, open(os.path.join(out, name + '.puppet.json'), 'w'), indent=1, default=str)
    print('SETUP FAILED', name, repr(e))
    sys.exit(0)
C.init_snap = C.snap_all()
mesh_objs = [bpy.data.objects[n] for n in R.map['meshes']]


def mesh_world():
    R.rebind()
    dg = bpy.context.evaluated_depsgraph_get()
    outv = []
    for ob in mesh_objs:
        ev = ob.evaluated_get(dg)
        me = ev.data
        v = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get('co', v)
        Mo = np.array(ob.matrix_world)
        outv.append(v.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3])
    return np.concatenate(outv)


def edges_of():
    es, off = [], 0
    for ob in mesh_objs:
        e = np.empty(len(ob.data.edges) * 2, np.int32)
        ob.data.edges.foreach_get('vertices', e)
        es.append(e.reshape(-1, 2) + off)
        off += len(ob.data.vertices)
    return np.vstack(es)


E = edges_of()
V0 = mesh_world()
L0 = np.linalg.norm(V0[E[:, 0]] - V0[E[:, 1]], axis=1)
okE = L0 > 1e-9
size = float(np.linalg.norm(V0.max(0) - V0.min(0)))
res['size_m'] = size


def settle_all(d, cap=400):
    n = 0
    while d.pending and n < cap:
        d.settle()
        n += 1
    return n


def polish_all(d, cap=300):
    n = 0
    while not d.is_tight and not d.pending and n < cap:
        d.polish()
        n += 1
    return n


def reset():
    C.restore_all(C.init_snap)
    C.mem = None
    C.pins = {}
    C.dirty = True
    R.clear_animation()
    R.rebind()


tips = [k for k in S.idx if k.endswith('.tip')]
# longest first: the tip farthest from the root joint
P0, D0 = R.joint_world()
P0w = np.array([R.to_world(p) for p in P0])      # solver units -> metres (the puppet scales small shapes up)
root = np.mean(P0w, axis=0)
tips.sort(key=lambda k: -float(np.linalg.norm(P0w[S.idx[k]] - root)))
# every 3rd, at most 4: spread over the shape
pick = tips[::max(1, len(tips) // 4)][:4]
drags = []
for k in pick:
    reset()
    j = S.idx[k]
    t0 = time.perf_counter()
    d = C.begin_drag(j)
    p0 = R.to_world(d.pose0.P[j])
    tot = (R.up + R.fwd) * 0.25 * size
    n = 20
    for i in range(1, n + 1):
        t = i / n
        t = t * t * (3 - 2 * t)
        d.move(p0 + tot * t)
    settle_all(d)
    polish_all(d)
    d.finish(False, bpy.context.scene.frame_current)
    C.end_drag()
    dt = time.perf_counter() - t0
    P, D = R.joint_world()
    Pw = np.array([R.to_world(p) for p in P])
    miss = float(np.linalg.norm(Pw[j] - (p0 + tot)))
    V = mesh_world()
    Lp = np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1)
    ratio = np.where(okE, Lp / np.maximum(L0, 1e-9), 1.0)
    moved = np.linalg.norm(Pw - P0w, axis=1)
    drags.append({'tip': k, 'miss_mm': miss * 1e3, 'miss_pct_size': 100 * miss / size, 'joints_moved': int((moved > 0.01 * size).sum()),
                  'edge_stretch_max': float(ratio.max()), 'edge_stretch_p999': float(np.quantile(ratio, 0.999)), 'seconds': dt,
                  'mesh_moved_max_pct_size': float(100 * np.linalg.norm(V - V0, axis=1).max() / size)})
reset()
res['drags'] = drags
json.dump(res, open(os.path.join(out, name + '.puppet.json'), 'w'), indent=1, default=str)
print('RESULT %-22s map joints %d solver joints %s chest %s limbs %d tail %d free %d pins %s drags: %s' % (
    name, res['map_joints'], res.get('solver_joints'), res['chest'], res['branch_classes']['limb'], res['branch_classes']['tail'],
    res['branch_classes']['free'], len(res['default_pins']),
    [(d['tip'][:14], round(d['miss_pct_size'], 2), round(d['edge_stretch_max'], 2)) for d in drags]), flush=True)
