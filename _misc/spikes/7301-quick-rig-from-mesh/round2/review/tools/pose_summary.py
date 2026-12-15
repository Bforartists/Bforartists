"""pose_summary.py TAG1 TAG2 ... - summary of rr/results/<tag>_AUTO/*.pose.json: follow (all limb vertices, the builder's measure), follow_out (limb vertices outside the parent's
volume only, the review's measure), stretch; per shape and the medians. --names a,b restricts the shapes."""
import os, sys, json, glob
import numpy as np
RR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'rr', 'results')
args = [x for x in sys.argv[1:] if not x.startswith('--')]
opt = dict(x[2:].split('=') for x in sys.argv[1:] if x.startswith('--'))
D = {t: {os.path.basename(f)[:-10]: json.load(open(f)) for f in glob.glob(os.path.join(RR, t + '_AUTO', '*.pose.json'))} for t in args}
names = sorted(set.intersection(*[set(d) for d in D.values()]))
if 'names' in opt:
    names = [n for n in opt['names'].split(',') if n in names]
med = lambda xs: float(np.median([x for x in xs if x is not None])) if any(x is not None for x in xs) else float('nan')
if opt.get('rows', '1') == '1':
    print('%-20s' % 'shape' + ''.join('| %-38s' % t for t in args))
    for n in names:
        row = '%-20s' % n
        for t in args:
            r = D[t][n]
            f = lambda v: ' -  ' if v is None else '%.2f' % v
            row += '| fol %s out %s min %s str %5.2f     ' % (f(r['follow_median']), f(r.get('follow_out_median')), f(r['follow_min']), r['stretch_max'])
        print(row)
for t in args:
    rs = [D[t][n] for n in names]
    print('%-14s shapes %d  follow median-of-medians %.3f  mean-of-mins %.3f | follow_out median-of-medians %.3f  mean-of-mins %.3f | stretch max median %.2f  p99.9 median %.2f  >3: %d  stay median %.3f' % (
        t, len(rs), med([r['follow_median'] for r in rs]), float(np.mean([r['follow_min'] for r in rs if r['follow_min'] is not None])),
        med([r.get('follow_out_median') for r in rs]), float(np.mean([r['follow_out_min'] for r in rs if r.get('follow_out_min') is not None])),
        med([r['stretch_max'] for r in rs]), med([r['stretch_p999'] for r in rs]), sum(1 for r in rs if r['stretch_max'] > 3), med([r['stay_median'] for r in rs])))
