"""summ_pose.py - R3 table from results/<tag>_<weights>/*.pose.json. Usage: python summ_pose.py <dir1> [<dir2> ...]  (prints one markdown table per dir)"""
import sys, os, json
import numpy as np
W = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'results'))
def f(x, d=2):
    return '-' if x is None else ('%.' + str(d) + 'f') % x
for d in sys.argv[1:]:
    rd = os.path.join(W, d)
    rows = [json.load(open(os.path.join(rd, x))) for x in sorted(os.listdir(rd)) if x.endswith('.pose.json')]
    print('\n### %s\n' % d)
    print('| mesh | vertices | zero weight | sum != 1 | limbs tested | follow median / min | stay median / min | worst edge stretch (max / 99.9 %) | Automatic fell back |')
    print('|---|---|---|---|---|---|---|---|---|')
    fm, sm, st, st9 = [], [], [], []
    for r in rows:
        print('| %s | %d | %d | %d | %d | %s / %s | %s / %s | %.1f / %.1f | %s |' % (r['mesh'], r['vertices'], r['zero_weight'], r['bad_sum'], r['matched'], f(r['follow_median']), f(r['follow_min']),
              f(r['stay_median'], 3), f(r['stay_min'], 3), r['stretch_max'], r['stretch_p999'], ', '.join(r['fallback']) or 'no'))
        if r['follow_median'] is not None:
            fm.append(r['follow_median']); sm.append(r['stay_median'] if r['stay_median'] is not None else 1.0)
        st.append(r['stretch_max']); st9.append(r['stretch_p999'])
    print('| **%d meshes** | | %d | %d | | median of medians %.2f | %.3f | median %.1f / %.1f | %d |' % (len(rows), sum(r['zero_weight'] for r in rows), sum(r['bad_sum'] for r in rows),
          np.median(fm), np.median(sm), np.median(st), np.median(st9), sum(1 for r in rows if r['fallback'])))
