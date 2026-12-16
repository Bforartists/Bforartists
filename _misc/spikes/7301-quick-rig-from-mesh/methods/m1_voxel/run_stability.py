"""run_stability.py - same mesh transformed in four ways; each result is saved with the transformed truth.
Variants: rot37 (37 deg about Z then 37 deg about X), scale0.1, scale10, retri (joined to quads, cut on the longest diagonal), retri_flip (30 % of the edges rotated; can fold the surface),
subdiv (every edge split once, then triangulated; 4x the triangles, same shape).
Usage (through run_bfa.sh): run_stability.py -- name,name  [outdir]
Writes <outdir>/<name>__<variant>.skel.json and <name>__<variant>.truth.json; score with score_stability.py."""
import sys, os, json, math, time
import numpy as np
import bpy, bmesh
from mathutils import Matrix
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import skeletonize as sk
MESHES = os.path.normpath(os.path.join(HERE, '..', '..', 'meshes', 'out'))
a = sys.argv[sys.argv.index('--') + 1:]
names = a[0].split(',')
out = a[1] if len(a) > 1 else os.path.join(HERE, 'stab')
os.makedirs(out, exist_ok=True)
man = json.load(open(os.path.join(MESHES, 'manifest.json')))


def variants():
    yield 'rot37', Matrix.Rotation(math.radians(37), 4, 'X') @ Matrix.Rotation(math.radians(37), 4, 'Z'), None
    yield 'scale0.1', Matrix.Scale(0.1, 4), None
    yield 'scale10', Matrix.Scale(10.0, 4), None
    yield 'retri', Matrix.Identity(4), 'retri'
    yield 'retri_flip', Matrix.Identity(4), 'retri_flip'
    yield 'subdiv', Matrix.Identity(4), 'subdiv'


def modify(obj, kind):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    if kind == 'retri':
        # pairs of triangles are joined to quads and cut along the longest diagonal: a new triangulation, same surface
        bmesh.ops.join_triangles(bm, faces=bm.faces[:], angle_face_threshold=0.7, angle_shape_threshold=0.7)
        bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='LONG_EDGE')
    elif kind == 'retri_flip':
        rng = np.random.default_rng(5)
        edges = [e for e in bm.edges if len(e.link_faces) == 2]
        pick = [e for e in edges if rng.random() < 0.3]
        bmesh.ops.rotate_edges(bm, edges=pick, use_ccw=False)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
    elif kind == 'subdiv':
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()


for name in names:
    truth = json.load(open(os.path.join(MESHES, name + '.skel.json')))
    for vname, M, kind in variants():
        if os.environ.get('STAB_ONLY') and vname not in os.environ['STAB_ONLY'].split(','):
            continue
        bpy.ops.wm.open_mainfile(filepath=os.path.join(MESHES, name + '.blend'))
        objs = [bpy.data.objects[o] for o in man[name]['objects']]
        for o in objs:
            if kind:
                modify(o, kind)
            o.matrix_world = M @ o.matrix_world
        bpy.context.view_layer.update()
        t = time.perf_counter()
        res = sk.skeletonize(objs)
        dt = time.perf_counter() - t
        meta = res.pop('meta')
        Mn = np.array(M)
        s = float(np.cbrt(abs(np.linalg.det(Mn[:3, :3]))))
        tn = np.array(truth['nodes'])
        tx = tn[:, :3] @ Mn[:3, :3].T + Mn[:3, 3]
        t2 = dict(truth)
        t2['nodes'] = np.hstack([tx, tn[:, 3:4] * s]).tolist()
        base = os.path.join(out, '%s__%s' % (name, vname))
        json.dump(res, open(base + '.skel.json', 'w'))
        json.dump(t2, open(base + '.truth.json', 'w'))
        json.dump({'seconds': dt, 'stats': meta['stats']}, open(base + '.meta.json', 'w'), default=float)
        print('%-16s %-9s %6.2fs nodes %d h %.5f tris %s' % (name, vname, dt, len(res['nodes']), meta['stats']['h'], 'n/a'), flush=True)
