"""classify_sheet.py - thickness statistics per mesh: how much of the surface belongs to a SHEET (review, combination a).

For 4000 area-weighted surface samples p (normal n, all objects as one shape, world space):
  t      = inward ray distance to the far wall (first hit whose normal points along the ray; other shells skipped)
  m      = p - n * t / 2  (a point in the middle of the local wall)
  w      = shortest of 12 rays from m in the tangent plane (perpendicular to n), capped at 20 t
  sheet  = w / (t / 2).   Tube or blob: the shortest in-plane direction meets the wall after about the radius -> ~1.
         Sheet: every in-plane direction runs along the sheet -> large.
Result per mesh: share of samples (area) with sheet > 2, > 3, > 4, and the median.
Usage (run_bfa.sh): classify_sheet.py -- --meshdir DIR --out file.json
"""
import sys, os, json, math
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'code', 'm1'))
import importlib.util
spec = importlib.util.spec_from_file_location('m1c', os.path.join(HERE, 'code', 'm1', 'skeletonize.py'))
M1 = importlib.util.module_from_spec(spec); spec.loader.exec_module(M1)


def sheetness(objs, n=4000, seed=3):
    V, T = M1.gather_triangles(objs)
    diag = float(np.linalg.norm(V.max(0) - V.min(0)))
    bvh = BVHTree.FromPolygons([tuple(v) for v in V.tolist()], [tuple(t) for t in T.tolist()])
    rng = np.random.default_rng(seed)
    P, N, ok = M1.surface_samples(V, T, n, rng)
    eps = 1e-5 * diag
    out = []
    for p, nn, o in zip(P, N, ok):
        if not o:
            continue
        d3 = Vector(-nn)
        o3 = Vector(p - nn * eps)
        t = None
        for _ in range(4):
            loc, nor, idx, dist = bvh.ray_cast(o3, d3)
            if loc is None:
                break
            if np.dot(np.array(nor), -nn) > 0.3:
                t = float(np.linalg.norm(np.array(loc) - p)); break
            o3 = Vector(np.array(loc) - nn * eps)
        if t is None or t <= 0:
            continue
        m = p - nn * t / 2
        a = np.array([1.0, 0, 0]) if abs(nn[0]) < 0.9 else np.array([0, 1.0, 0])
        u = np.cross(nn, a); u /= np.linalg.norm(u); v = np.cross(nn, u)
        w = 20 * t
        for k in range(12):
            ang = k * math.pi / 6
            dvec = u * math.cos(ang) + v * math.sin(ang)
            loc, nor, idx, dist = bvh.ray_cast(Vector(m), Vector(dvec), 20 * t)
            if loc is not None:
                w = min(w, dist)
        out.append(w / (t / 2))
    s = np.array(out)
    return {'samples': int(len(s)), 'median': float(np.median(s)), 'gt2': float((s > 2).mean()), 'gt3': float((s > 3).mean()),
            'gt4': float((s > 4).mean())}


def main():
    a = sys.argv[sys.argv.index('--') + 1:]
    o = dict(zip([x.lstrip('-') for x in a[::2]], a[1::2]))
    man = json.load(open(os.path.join(o['meshdir'], 'manifest.json')))
    res = {}
    for name in man:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(o['meshdir'], name + '.blend'))
        objs = [bpy.data.objects[x] for x in man[name]['objects']]
        res[name] = sheetness(objs)
        print('SHEET %-20s %s' % (name, res[name]), flush=True)
    json.dump(res, open(o['out'], 'w'), indent=1)


main()
