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
orig = G.through_child
def tc(T, jn):
    r = orig(T, jn)
    if len(T.children[jn]) >= 2 and T.parent[jn] >= 0:
        g = T.g; rj = g.Rin[jn]
        info = []
        for c in T.children[jn]:
            far = G._walk_forward_plain(T, c, 3 * rj)[-1]
            info.append((round(G._volume_beyond(T, jn, c) * 1e6, 3), round(float(g.P[far][0] - (T.mirror or 0)), 3)))
        print('  stops', sorted(T.stops), 'cached', T.through[jn], 'par', T.parent[jn]); print('  FORK at', np.round(g.P[jn], 3).tolist(), 'rj %.3f' % rj, 'mirror', T.mirror, info, '->', r)
    return r
G.through_child = tc
R = PL.analyse(objs, PL.Options(), cursor=(0, 0, 0), raw=(j['nodes'], j['edges'], j['info']))
