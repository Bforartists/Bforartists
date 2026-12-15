"""score_stability.py - scores out/stab/<name>__<variant>.found.json against the transformed truth (system Python).
Prints a table of coverage, spurious fraction, end and branch difference per variant; writes out/stability.json."""
import os, sys, json, glob
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'meshes'))
import score as S
res = {}
for f in sorted(glob.glob(os.path.join(HERE, 'out', 'stab', '*.found.json'))):
    b = os.path.basename(f)[:-len('.found.json')]; name, var = b.split('__')
    t = json.load(open(f.replace('.found.json', '.truth.json'))); fo = json.load(open(f))
    r = S.score(t, fo)
    res.setdefault(name, {})[var] = {'f>t': r['found_to_truth']['mean_rel'], 't>f': r['truth_to_found']['mean_rel'], 'cover': r['chain_coverage']['fraction'],
                                     'spur': r['spurious']['fraction'], 'end': r['ends']['diff'], 'brn': r['branches']['diff'], 'cmp': r['components']['diff'], 'nodes': len(fo['nodes'])}
json.dump(res, open(os.path.join(HERE, 'out', 'stability.json'), 'w'), indent=1)
for name, v in res.items():
    print(name)
    for var, r in v.items():
        print('  %-9s f>t %.2f t>f %.2f cover %.2f spur %.2f end %+d brn %+d cmp %+d nodes %d' % (var, r['f>t'], r['t>f'], r['cover'], r['spur'], r['end'], r['brn'], r['cmp'], r['nodes']))
