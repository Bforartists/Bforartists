"""pose_table.py DIR... - stretch over edges not shorter than 0.1 x the median edge (degenerate near-zero edges excluded) from the .npz of rv_pose.py,
next to the plain numbers of the .json. Plain python."""
import json, os, sys, glob
import numpy as np
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'results')
print('%-34s %6s %9s %9s %8s %8s %8s %9s %8s' % ('run', 'bones', 'max(all)', 'max(rob)', 'p99.9', '>2', '>3', 'fol.med', 'fol>1r'))
for d in sys.argv[1:]:
    for f in sorted(glob.glob(os.path.join(R, d, '*.json'))):
        j = json.load(open(f)); z = np.load(f[:-5] + '.npz')
        V0, Vp, E = z['V0'], z['Vp'], z['E']
        El = np.linalg.norm(V0[E[:, 0]] - V0[E[:, 1]], axis=1); Lp = np.linalg.norm(Vp[E[:, 0]] - Vp[E[:, 1]], axis=1)
        ok = El >= 0.1 * np.median(El)
        r = Lp[ok] / El[ok]
        print('%-34s %6d %9.1f %9.2f %8.2f %8.4f %8.4f %9.2f %8.3f' % (d + '/' + os.path.basename(f)[:-5], j['bones'], j['stretch_max'], r.max(), np.quantile(r, 0.999),
              (r > 2).mean(), (r > 3).mean(), j['follow_med'], j['follow_gt1']))
