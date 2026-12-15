"""dbg_chains.py --code r2 --names a,b [--opts JSON]: print the chains (parent, role/name, link mode, joint positions) of the rigs, to read the structure."""
import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
import numpy as np
a = rv.args()
rv.use_code(a.get('code', 'r2'))
from bfa_quick_rig import pipeline as PL
opts = json.loads(a.get('opts', '{}'))
for n in a['names'].split(','):
    s, objs = rv.open_mesh(n)
    raw = None
    rf = os.path.join(rv.REV, 'raw', a.get('rawset', 'r1'), '%s__AUTO_0.60.json' % n)
    if os.path.exists(rf):
        j = json.load(open(rf)); raw = (j['nodes'], j['edges'], j['info'])
    R = PL.analyse(objs, PL.Options(**opts), cursor=(0, 0, 0), raw=raw)
    print('==', n, R.info.get('method'), 'bones', len(R.bones), 'hubs', R.info.get('hubs_merged'), 'roles', R.info.get('roles'), 'sym', R.info.get('symmetric'), R.info.get('sym_pairs'))
    for pi, chs in enumerate(R.chains):
        for i, c in enumerate(chs):
            print('  chain %2d %-12s par %2d %-9s side %-1s pair %2d nb %2d L %.3f  start %s end %s' % (i, c.name, c.parent, c.link_mode, c.side, c.pairs, len(c.pts) - 1, c.length(),
                  np.round(c.pts[0], 3).tolist(), np.round(c.pts[-1], 3).tolist()))
    print('  bone names', [b['name'] for b in R.bones][:40])
