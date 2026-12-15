"""run_all.py - run skeletonize() on the test meshes inside Bforartists (headless).

Purpose
    Loads ..\\..\\meshes\\out\\<name>.blend, runs m2_spheres with the SAME default parameters for every mesh,
    writes out\\<name>.skel.json (or out\\<tag>\\<name>.skel.json for variants) and appends the timing and
    counts to a timing json.  Variants (stability tests) also write the transformed truth next to the result.

Usage (see run_bfa.sh):  run_all.py -- [--names a,b,c] [--detail 0.5] [--tag NAME] [--xform none|rotzx|s0.1|s10|subdiv]
    --tag: output sub-folder (default: none = out\\ itself; timing file out\\timing.json or out\\<tag>\\timing.json)
Connects to: skeletonize.py (same folder), score_all.py (scores the files), draw_pics.py (pictures).
"""
import sys
import os
import json
import math

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy          # noqa: E402
import bmesh        # noqa: E402
import mathutils    # noqa: E402
import numpy as np  # noqa: E402
import skeletonize as sk  # noqa: E402

MESHES = os.path.normpath(os.path.join(HERE, '..', '..', 'meshes', 'out'))


def args():
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    o = dict(names=None, detail=None, tag='', xform='none', params={})
    i = 0
    while i < len(a):
        if a[i] == '--names':
            o['names'] = a[i + 1].split(',')
            i += 2
        elif a[i] == '--detail':
            o['detail'] = float(a[i + 1])
            i += 2
        elif a[i] == '--tag':
            o['tag'] = a[i + 1]
            i += 2
        elif a[i] == '--xform':
            o['xform'] = a[i + 1]
            i += 2
        elif a[i] == '--set':          # --set key=value (float)
            k, v = a[i + 1].split('=')
            o['params'][k] = float(v) if v not in ('True', 'False') else v == 'True'
            i += 2
        else:
            i += 1
    return o


def xform_matrix(kind):
    if kind == 'rotzx':
        Rz = mathutils.Matrix.Rotation(math.radians(37), 4, 'Z')
        Rx = mathutils.Matrix.Rotation(math.radians(37), 4, 'X')
        return Rx @ Rz
    if kind == 's0.1':
        return mathutils.Matrix.Scale(0.1, 4)
    if kind == 's10':
        return mathutils.Matrix.Scale(10.0, 4)
    return mathutils.Matrix.Identity(4)


def subdivide_objects(objs):
    for ob in objs:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bm.to_mesh(ob.data)
        bm.free()


def main():
    o = args()
    man = json.load(open(os.path.join(MESHES, 'manifest.json')))
    names = o['names'] or list(man.keys())
    outdir = os.path.join(HERE, 'out', o['tag']) if o['tag'] else os.path.join(HERE, 'out')
    os.makedirs(outdir, exist_ok=True)
    params = dict(o['params'])
    if o['detail'] is not None:
        params['detail'] = o['detail']
    T = xform_matrix(o['xform'])
    Tn = np.array(T)
    scale = float(np.cbrt(abs(np.linalg.det(Tn[:3, :3]))))
    timing = {}
    for name in names:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(MESHES, name + '.blend'))
        objs = [bpy.data.objects[n] for n in man[name]['objects']]
        if o['xform'] == 'subdiv':
            subdivide_objects(objs)
        for ob in objs:
            ob.matrix_world = T @ ob.matrix_world
        res = sk.skeletonize(objs, **params)
        res['name'] = name
        stats = res.pop('stats')
        with open(os.path.join(outdir, name + '.skel.json'), 'w') as f:
            json.dump(res, f)
        # transformed truth for variant scoring
        if o['xform'] != 'none':
            tr = json.load(open(os.path.join(MESHES, name + '.skel.json')))
            P = np.array([n[:3] for n in tr['nodes']])
            P = P @ Tn[:3, :3].T + Tn[:3, 3]
            tr['nodes'] = [[*map(float, P[i]), tr['nodes'][i][3] * scale] for i in range(len(P))]
            json.dump(tr, open(os.path.join(outdir, name + '.truth.json'), 'w'))
        timing[name] = stats
        print('%-22s tris %7d  nodes %5d  total %.2fs  (build %.2f spheres %.2f extract %.2f prune %.2f)' % (
            name, stats['triangles'], stats['nodes'], stats['time_total_s'], stats['time_build_s'],
            stats['time_spheres_s'], stats['time_extract_s'], stats['time_prune_s']), flush=True)
    tp = os.path.join(outdir, 'timing.json')
    old = json.load(open(tp)) if os.path.exists(tp) else {}
    old.update(timing)
    json.dump(old, open(tp, 'w'), indent=1)


main()
