"""dbg_main.py - review: the chain structure (chain name, parent chain, first and last joint) of a shape under option sets; hubs merged, symmetric share."""
import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
import numpy as np
a = rv.args()
rv.use_code(a.get('code', 'r2'))
from bfa_quick_rig import pipeline as PL, graph as G
for n in a['names'].split(','):
    s, objs = rv.open_mesh(n)
    rawf = os.path.join(rv.REV, 'raw', 'r2', '%s__AUTO_0.60.json' % n)
    j = json.load(open(rawf))
    for label, opts in (('default', {}), ('no hub merge', {'merge_hubs': False})):
        R = PL.analyse(objs, PL.Options(**opts), cursor=(0, 0, 0), raw=(j['nodes'], j['edges'], j['info']))
        print('MAIN', n, label, 'hubs', R.info.get('hubs_merged'), 'sym', round(R.info.get('symmetry_share', 0), 3), 'roles', R.info.get('roles'))
        for ch in R.chains[0]:
            print('     %-10s parent %2d side %-2s first %s last %s joints %d' % (ch.name, ch.parent, ch.side, np.round(ch.pts[0], 2).tolist(), np.round(ch.pts[-1], 2).tolist(), len(ch.pts)))
