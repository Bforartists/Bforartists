"""dev2.py - development: run skeletonize_arrays on dump arrays with system Python, write out/<name>.<tag>.skel.json, score.
Usage: python dev2.py tag name[,name...] [key=value ...]"""
import sys, os, json, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import skeletonize as sk, score_one
tag, names = sys.argv[1], sys.argv[2].split(','); params = {}
for a in sys.argv[3:]:
    k, v = a.split('='); params[k] = float(v) if ('.' in v or 'e' in v) else int(v)
M = os.path.join(HERE, '..', '..', 'meshes')
for name in names:
    d = np.load(os.path.join(M, 'dump', name + '.npz'))
    t = time.time(); r = sk.skeletonize_arrays(d['V'].astype(float), d['F'].astype(np.int64), **params)
    json.dump({'name': name, 'nodes': r['nodes'], 'edges': r['edges']}, open(os.path.join(HERE, 'out', '%s.%s.skel.json' % (name, tag)), 'w'))
    print(name, '%.2fs' % (time.time() - t), {k: round(v, 2) for k, v in r['timing'].items()}, r['info'])
res = score_one.run(names, '.' + tag)
for n, r in res.items():
    print('%-20s f>t %.2f t>f %.2f cover %.2f spur %.2f end %+d brn %+d cmp %+d rr %s' % (n, r['found_to_truth']['mean_rel'], r['truth_to_found']['mean_rel'], r['chain_coverage']['fraction'], r['spurious']['fraction'], r['ends']['diff'], r['branches']['diff'], r['components']['diff'], r['radius_ratio_median']))
