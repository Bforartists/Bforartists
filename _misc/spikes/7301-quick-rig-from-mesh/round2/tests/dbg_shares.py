"""dbg_shares.py --names a,b: volume and length share of every chain (own part only) of the rig, to calibrate the Detail scale."""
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
    rf = os.path.join(rv.REV, 'raw', 'r1', '%s__AUTO_0.60.json' % n)
    j = json.load(open(rf)); raw = (j['nodes'], j['edges'], j['info'])
    R = PL.analyse(objs, PL.Options(**opts), cursor=(0, 0, 0), raw=raw)
    chs = [c for p in R.chains for c in p]
    def vol(c):
        P, r = c.pts, c.rad
        L = np.linalg.norm(np.diff(P, axis=0), axis=1)
        return float((0.25 * (r[:-1] + r[1:]) ** 2 * L).sum())
    tv = sum(vol(c) for c in chs); tl = sum(c.length() for c in chs)
    has_child = {c.parent for c in chs if c.parent >= 0}
    tr = rv.truth(n)
    print('==', n, 'truth chains', [(c['name']) for c in tr['chains']] if tr else None)
    for i, c in enumerate(chs):
        print('  %2d %-10s %s leaf %d vol share %.4f len share %.3f len/size %.3f r %.4f' % (i, c.name, c.side, i not in has_child, vol(c) / tv, c.length() / tl, c.length() / np.ptp(R.V, axis=0).max(), float(np.mean(c.rad))))
