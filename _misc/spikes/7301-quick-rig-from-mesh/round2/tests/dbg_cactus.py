import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K
import numpy as np, bpy
from bfa_quick_rig import pipeline as PL, graph as G
a = K.parse_args()
n = a.get('mesh', 'cactus')
s, objs = K.open_mesh(n)
j = json.load(open(os.path.join(K.WORK, 'results', 'raw', '%s__LIMBS_0.60.json' % n)))
for pj in (False, True):
    R = PL.analyse(objs, PL.Options(shape='LIMBS', place_junctions=pj), raw=(j['nodes'], j['edges'], j['info']))
    g = R.graph
    print('place_junctions', pj, 'moves', R.info.get('junction_moves'))
    t = K.truth(n)
    tn = np.array(t['nodes'])
    for c in t['chains']:
        if c['parent']:
            print(' truth start', c['name'], np.round(tn[c['nodes'][0]][:3], 3), 'r', round(tn[c['nodes'][0]][3], 3))
    for ch in R.chains[0]:
        print(' chain', ch.name, 'parent', ch.parent, 'attach', np.round(ch.pts[0], 3), 'nb', len(ch.pts) - 1, 'first pts', np.round(ch.pts[:3], 3).tolist())
