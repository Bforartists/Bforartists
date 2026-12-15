"""retri_test.py - re-triangulated input (failure class "re-triangulated meshes"), all methods incl. combination b.
The mesh is re-triangulated in memory: a random third (seed 5) of the edges whose two faces are within 15 degrees of
each other are rotated (bmesh rotate_edges), so the surface shape does not fold; every method then runs at its
defaults and the graph is written to claims/retri/<method>/<name>.skel.json (scored against the unchanged truth).
Usage (run_bfa.sh): retri_test.py -- --names a,b
"""
import sys, os, json, math, time, importlib.util
import bpy, bmesh
import numpy as np
R = os.path.dirname(os.path.abspath(__file__))
MESH = os.path.normpath(os.path.join(R, '..', '..', 'meshes', 'out'))


def load(p):
    spec = importlib.util.spec_from_file_location('mod_' + os.path.basename(os.path.dirname(p)), p)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def retri(ob, seed=5):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bm.normal_update()
    rng = np.random.default_rng(seed)
    cand = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(10) < math.radians(15)]
    pick = [cand[i] for i in rng.choice(len(cand), len(cand) // 3, replace=False)]
    res = bmesh.ops.rotate_edges(bm, edges=pick, use_ccw=False)
    n = len(res.get('edges', []))
    bm.to_mesh(ob.data); bm.free()
    ob.data.update()
    return n, len(cand)


a = sys.argv[sys.argv.index('--') + 1:]
names = a[a.index('--names') + 1].split(',')
man = json.load(open(os.path.join(MESH, 'manifest.json')))
mods = {k: load(os.path.join(R, 'code', k, 'skeletonize.py')) for k in ('m1', 'm2', 'm3', 'combo_b')}
for name in names:
    bpy.ops.wm.open_mainfile(filepath=os.path.join(MESH, name + '.blend'))
    objs = [bpy.data.objects[o] for o in man[name]['objects']]
    rot = [retri(o) for o in objs]
    for k, mod in mods.items():
        t = time.perf_counter()
        res = mod.skeletonize(objs)
        dt = time.perf_counter() - t
        g = {'name': name, 'nodes': [list(map(float, x)) for x in res['nodes']], 'edges': [list(map(int, e)) for e in res['edges']]}
        od = os.path.join(R, 'claims', 'retri', k); os.makedirs(od, exist_ok=True)
        json.dump(g, open(os.path.join(od, name + '.skel.json'), 'w'))
        print('RETRI %-20s %-8s rotated %s  %.2fs nodes %d' % (name, k, rot, dt, len(g['nodes'])), flush=True)
