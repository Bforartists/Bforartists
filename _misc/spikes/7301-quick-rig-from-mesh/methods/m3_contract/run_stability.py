"""run_stability.py - stability test (inside Bforartists, headless): the same mesh rotated 37 degrees about Z then X,
scaled 0.1 and 10, re-triangulated (a third of the interior edges flipped) and subdivided once
(every edge cut, triangles stay triangles) gives nearly the same graph?
Usage: bforartists -b ... --python run_stability.py -- name [name ...]
Writes out/stab/<name>__<variant>.found.json and .truth.json (truth transformed the same way; scale also scales
radii). score_stability.py (system Python) scores found against transformed truth.
Connected to: skeletonize.py (skeletonize_arrays, default parameters), ..\\..\\meshes (truth)."""
import sys, os, json, time
import numpy as np
import bpy, bmesh
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import skeletonize as sk
MESHES = '" + os.environ.get("RIG_WORK", ".") + "/wp_l_quickrig/meshes/out'
names = sys.argv[sys.argv.index('--') + 1:]
os.makedirs(os.path.join(HERE, 'out', 'stab'), exist_ok=True)

def rot(a, axis):
    c, s = np.cos(a), np.sin(a)
    if axis == 'z': return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
R = rot(np.radians(37), 'z') @ rot(np.radians(37), 'x')

def via_bmesh(V, F, op):
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in V]
    for f in F:
        try: bm.faces.new([vs[i] for i in f])
        except ValueError: pass
    bm.verts.index_update(); bm.edges.ensure_lookup_table(); bm.faces.index_update()
    if op == 'retri':
        # flip a random third of the interior edges (different triangulation, same surface; fixed seed)
        rs = np.random.RandomState(5)
        cand = [e for e in bm.edges if len(e.link_faces) == 2 and rs.rand() < 0.33]
        done = set()
        for e in cand:
            if e.is_valid and not any(f.index in done for f in e.link_faces):
                for f in e.link_faces: done.add(f.index)
                bmesh.ops.rotate_edges(bm, edges=[e], use_ccw=False)
        bm.faces.index_update()
    else:
        bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=1, use_grid_fill=True)
        bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bm.verts.index_update()
    V2 = np.array([v.co[:] for v in bm.verts], float)
    F2 = np.array([[v.index for v in f.verts] for f in bm.faces], np.int64)
    bm.free()
    return V2, F2

def tf_truth(t, M, s):
    nodes = np.array(t['nodes'], float)
    xyz = nodes[:, :3] @ M.T * 1.0
    return {'name': t['name'], 'nodes': [[*xyz[i], nodes[i, 3] * s] for i in range(len(xyz))], 'edges': t['edges'], 'chains': t.get('chains')}

summary = {}
for name in names:
    bpy.ops.wm.open_mainfile(filepath='%s/%s.blend' % (MESHES, name))
    obs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    V, F = sk._gather(obs)
    truth = json.load(open('%s/%s.skel.json' % (MESHES, name)))
    variants = {'base': (V, F, np.eye(3), 1.0), 'rot37': (V @ R.T, F, R, 1.0), 'scale0.1': (V * 0.1, F, np.eye(3) * 0.1, 0.1),
                'scale10': (V * 10, F, np.eye(3) * 10, 10.0)}
    for op in ('retri', 'subdiv'):
        V2, F2 = via_bmesh(V, F, op)
        variants[op] = (V2, F2, np.eye(3), 1.0)
    for vn, (Vv, Fv, M, s) in variants.items():
        t0 = time.perf_counter()
        r = sk.skeletonize_arrays(Vv, Fv)
        dt = time.perf_counter() - t0
        json.dump({'name': name, 'nodes': r['nodes'], 'edges': r['edges']}, open(os.path.join(HERE, 'out', 'stab', '%s__%s.found.json' % (name, vn)), 'w'))
        json.dump(tf_truth(truth, M, s), open(os.path.join(HERE, 'out', 'stab', '%s__%s.truth.json' % (name, vn)), 'w'))
        os.makedirs(os.path.join(HERE, 'tmp', 'stab_meshes'), exist_ok=True)
        np.savez_compressed(os.path.join(HERE, 'tmp', 'stab_meshes', '%s__%s.npz' % (name, vn)), V=Vv, F=Fv)
        print(name, vn, 'tris', len(Fv), 'nodes', len(r['nodes']), '%.2fs' % dt, flush=True)
