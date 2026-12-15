"""score_one.py - score out/<name><tag>.skel.json against the truth with ..\\..\\meshes\\score.py (system Python).
Usage: python score_one.py [--tag t] [name ...]   -> prints a table, writes out/scores<tag>.json
Also adds own numbers: radius ratio (found radius / truth radius at the nearest truth point, median over
found nodes that lie within one truth radius of the truth line)."""
import sys, os, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
M = os.path.join(HERE, '..', '..', 'meshes')
sys.path.insert(0, M)
import score as S
ALL = ["duck_rubber", "tree_bare", "tree_bare_shells", "tree_bare_dense", "tentacle", "snake_coiled", "tail_fluffy",
       "hose_loop", "octopus", "starfish", "glove_hand", "cactus", "teddy_biped", "balloon_dog", "flower_stalk",
       "lamp_desk", "scarf_ribbon", "duck_rubber_lowpoly", "tentacle_open", "robot_arm_blocks"]

def radius_ratio(truth, found):
    tx, tr, te = S._graph(truth); fx, fr, fe = S._graph(found)
    if not len(fx): return None
    A, B = tx[te[:, 0]], tx[te[:, 1]]
    d, r = S._nearest(fx, A, B, tr[te[:, 0]], tr[te[:, 1]])
    ok = d <= r
    if ok.sum() == 0: return None
    return float(np.median(fr[ok] / np.maximum(r[ok], 1e-9)))

def run(names, tag='', truth_dir=None, found_dir=None):
    truth_dir = truth_dir or os.path.join(M, 'out'); found_dir = found_dir or os.path.join(HERE, 'out')
    res = {}
    for n in names:
        fp = os.path.join(found_dir, '%s%s.skel.json' % (n, tag))
        if not os.path.exists(fp): continue
        t = json.load(open(os.path.join(truth_dir, n + '.skel.json'))); f = json.load(open(fp))
        r = S.score(t, f); r['radius_ratio_median'] = radius_ratio(t, f); res[n] = r
    return res

if __name__ == '__main__':
    a = sys.argv[1:]; tag = ''
    if '--tag' in a:
        tag = '.' + a[a.index('--tag') + 1]; del a[a.index('--tag'):a.index('--tag') + 2]
    names = a or ALL
    res = run(names, tag)
    json.dump(res, open(os.path.join(HERE, 'out', 'scores%s.json' % tag), 'w'), indent=1)
    tm = {}
    tp = os.path.join(HERE, 'out', 'timing%s.json' % tag)
    if os.path.exists(tp): tm = json.load(open(tp))
    print('%-20s %6s %6s %6s %6s %5s %5s %5s %7s %7s %5s %6s' % ('mesh', 'f>t', 't>f', 'cover', 'spur', 'end', 'brn', 'cmp', 'rr_med', 'nodes', 'sec', ''))
    for n, r in res.items():
        print('%-20s %6.2f %6.2f %6.2f %6.2f %+5d %+5d %+5d %7s %7d %5.1f' % (n, r['found_to_truth']['mean_rel'] or -1, r['truth_to_found']['mean_rel'] or -1,
              r['chain_coverage']['fraction'], r['spurious']['fraction'], r['ends']['diff'], r['branches']['diff'], r['components']['diff'],
              ('%.2f' % r['radius_ratio_median']) if r['radius_ratio_median'] else '-', tm.get(n, {}).get('nodes_final', 0), tm.get(n, {}).get('wall_s', 0)))
