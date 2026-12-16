import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
import numpy as np
a = rv.args()
rv.use_code('r2')
from bfa_quick_rig import pipeline as PL, graph as G
n = a['names']
s, objs = rv.open_mesh(n)
j = json.load(open(os.path.join(rv.REV, 'raw', 'r1', '%s__AUTO_0.60.json' % n)))
orig = G.merge_hubs
def mh(g, bvh=None, factor=1.0, **k):
    J = [i for i in range(len(g)) if len(g.adj[i]) >= 3]
    print('junctions', [(i, round(float(g.Rin[i]), 4), round(float(g.R[i]), 4), len(g.adj[i]), np.round(g.P[i], 3).tolist()) for i in J])
    for u in J:
        for v in g.adj[u]:
            L = 0; prev = u; cur = v
            while True:
                L += float(np.linalg.norm(g.P[cur] - g.P[prev]))
                if len(g.adj[cur]) != 2: break
                nx = [x for x in g.adj[cur] if x != prev]
                prev, cur = cur, nx[0]
            if len(g.adj[cur]) >= 3 and cur > u:
                print('  pair', u, cur, 'len %.4f' % L, 'rin %.4f %.4f' % (g.Rin[u], g.Rin[cur]), 'ratio %.2f' % (L / max(g.Rin[u], g.Rin[cur])))
    return orig(g, bvh, factor, **k)
G.merge_hubs = mh
PL.analyse(objs, PL.Options(), cursor=(0, 0, 0), raw=(j['nodes'], j['edges'], j['info']))
