"""probe_flat.py - review, point 2: is a 'flat radius' (median distance to the surface over 26 ray directions) a cheap way to see a flat palm? For every pair of
junctions (3+ neighbours) joined by a short path (< 4 inside radii): path length, both inside radii, both flat radii. Uses raw/r2 centre lines. Args: --names all38|a,b"""
import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
import numpy as np
from mathutils import Vector
a = rv.args()
rv.use_code(a.get('code', 'r2'))
from bfa_quick_rig import pipeline as PL, graph as G
names = [n for _, n in rv.all_names(('orig', 'heldout', 'new', 'new2'))] if a['names'] == 'all38' else a['names'].split(',')
D = []
for x in (-1, 0, 1):
    for y in (-1, 0, 1):
        for z in (-1, 0, 1):
            if (x, y, z) != (0, 0, 0):
                D.append(np.array([x, y, z], float) / np.linalg.norm([x, y, z]))


def flat_r(bvh, p, far):
    ds = []
    for d in D:
        hit = bvh.ray_cast(Vector(p.tolist()), Vector(d.tolist()), far)
        ds.append(hit[3] if hit[0] is not None else far)
    return float(np.median(ds))


orig = G.merge_hubs
for n in names:
    s, objs = rv.open_mesh(n)
    rawf = os.path.join(rv.REV, 'raw', 'r2', '%s__AUTO_0.60.json' % n)
    if not os.path.exists(rawf):
        continue
    j = json.load(open(rawf))
    rows = []

    def mh(g, bvh=None, factor=1.0, **k):
        J = [i for i in range(len(g)) if len(g.adj[i]) >= 3]
        far = 10 * max(max(g.Rin[i] for i in J), 1e-6) if J else 1.0
        fr = {i: flat_r(bvh, g.P[i], far) for i in J}
        for u in J:
            for v in g.adj[u]:
                L, prev, cur = 0.0, u, v
                while True:
                    L += float(np.linalg.norm(g.P[cur] - g.P[prev]))
                    if len(g.adj[cur]) != 2 or L > 4 * max(g.Rin[u], 1e-9):
                        break
                    nx = [x for x in g.adj[cur] if x != prev]
                    prev, cur = cur, nx[0]
                if len(g.adj[cur]) >= 3 and cur > u and L <= 4 * max(g.Rin[u], g.Rin[cur]):
                    rr = max(g.Rin[u], g.Rin[cur])
                    rows.append((round(L / rr, 2), round(fr[u] / max(g.Rin[u], 1e-9), 2), round(fr[cur] / max(g.Rin[cur], 1e-9), 2), round(L / max(fr[u], fr[cur]), 2)))
        return orig(g, bvh, factor, **k)
    G.merge_hubs = mh
    PL.analyse(objs, PL.Options(), cursor=(0, 0, 0), raw=(j['nodes'], j['edges'], j['info']))
    G.merge_hubs = orig
    print('FLAT %-20s %s' % (n, json.dumps(sorted(rows))), flush=True)
