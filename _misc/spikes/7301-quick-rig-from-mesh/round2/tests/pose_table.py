"""pose_table.py TAG1 TAG2 ...: compare results/<tag>_AUTO/*.pose.json (r2_pose.py): per shape follow median/min, stay median, stretch max / 99.9 %, and the totals."""
import sys, os, json
import numpy as np
REV = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
tags = sys.argv[1:]
data = {}
for t in tags:
    d = os.path.join(REV, 'results', t + '_AUTO')
    data[t] = {f[:-10]: json.load(open(os.path.join(d, f))) for f in os.listdir(d) if f.endswith('.pose.json')}
names = sorted(set.intersection(*[set(v) for v in data.values()]))
def f(x, k=2):
    return '  -  ' if x is None else ('%.*f' % (k, x))
print('%-20s' % 'mesh' + ''.join('| %-31s' % t for t in tags))
print('%-20s' % '' + ''.join('| fol med/min  stay  str  p999  ' for t in tags))
agg = {t: {'fm': [], 'fmin': [], 'stay': [], 'str': [], 'p999': [], 'n': 0} for t in tags}
for n in names:
    row = '%-20s' % n
    for t in tags:
        r = data[t][n]
        row += '| %s/%s  %s  %s  %s   ' % (f(r['follow_median']), f(r['follow_min']), f(r['stay_median']), f(r['stretch_max'], 1), f(r['stretch_p999'], 2))
        a = agg[t]
        if r['follow_median'] is not None: a['fm'].append(r['follow_median']); a['fmin'].append(r['follow_min'])
        if r['stay_median'] is not None: a['stay'].append(r['stay_median'])
        a['str'].append(r['stretch_max']); a['p999'].append(r['stretch_p999']); a['n'] += r['matched']
    print(row)
print('--- totals over %d shapes' % len(names))
for t in tags:
    a = agg[t]
    print('%-18s follow median of medians %.3f  mean of mins %.3f  stay median %.3f  stretch max median %.2f  p99.9 median %.2f  matched limbs %d' % (
        t, np.median(a['fm']), np.mean(a['fmin']), np.median(a['stay']), np.median(a['str']), np.median(a['p999']), a['n']))
