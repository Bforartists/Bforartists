"""dbg_through.py - review: every through-child decision on the final tree (after place_junctions): junction, children (volume beyond, cos of the turn), chosen."""
import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
import numpy as np
a = rv.args()
rv.use_code(a.get('code', 'r2'))
from bfa_quick_rig import pipeline as PL, graph as G
FLAG = {'final': False}
_pj = G.place_junctions
def pj(T, *k, **kw):
    r = _pj(T, *k, **kw); FLAG['final'] = True; return r
G.place_junctions = pj
_tc = G.through_child
seen = set()
def tc(T, j):
    r = _tc(T, j)
    if FLAG['final'] and len(T.children[j]) >= 2 and (id(T), j) not in seen:
        seen.add((id(T), j))
        g = T.g
        info = []
        for c in T.children[j]:
            v = G._volume_beyond(T, j, c)
            far = G._walk_forward_plain(T, c, 3.0 * max(g.Rin[j], 1e-9))[-1]
            info.append((c, round(v * 1e6, 1), np.round(g.P[far] - g.P[j], 2).tolist()))
        print('THROUGH j', j, np.round(g.P[j], 2).tolist(), 'parent', T.parent[j], 'chosen', r, info, flush=True)
    return r
G.through_child = tc
n = a['names']
s, objs = rv.open_mesh(n)
j = json.load(open(os.path.join(rv.REV, 'raw', 'r2', '%s__AUTO_0.60.json' % n)))
R = PL.analyse(objs, PL.Options(), cursor=(0, 0, 0), raw=(j['nodes'], j['edges'], j['info']))
