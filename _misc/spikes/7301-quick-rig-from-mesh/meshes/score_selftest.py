"""score_selftest.py - proves score.py on small graphs whose answers are known by hand.

Run:  python score_selftest.py        (system Python, numpy only). Prints PASS/FAIL per case, exit code 1 on failure.
Cases
    1  truth vs itself (synthetic Y tree and every out/*.skel.json): every distance 0, no topology change, coverage 1.
    2  straight line shifted sideways by half its radius: distances 0.5 radius, coverage 1, no spurious length.
    3  the same shifted by 1.5 radii: coverage 0, all found length is spurious.
    4  branch pruned: coverage = trunk share of the chain length, 1 end and 1 branch point fewer,
       truth-to-found distance large at the missing branch, found-to-truth still 0.
    5  extra twig added: spurious length = twig length, one more end point.
    6  graph cut in two: components 2 instead of 1.
    7  nodes duplicated per chain (as a per-chain exporter would write them): welded, same result as case 1.
"""
import os
import sys
import glob
import json
import copy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import score as S  # noqa: E402

FAILS = []


def check(name, cond, info=''):
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + info if info else ''))
    if not cond:
        FAILS.append(name)


def near(a, b, tol):
    return a is not None and abs(a - b) <= tol


def y_graph():
    # trunk 0-1-2 along Z (length 1), branch 1-3 from the middle to (0.5,0,1) (length 0.7071)
    return {'name': 'Y', 'nodes': [[0, 0, 0, 0.1], [0, 0, 0.5, 0.1], [0, 0, 1, 0.1], [0.5, 0, 1, 0.1]],
            'edges': [[0, 1], [1, 2], [1, 3]],
            'chains': [{'name': 'trunk', 'nodes': [0, 1, 2], 'parent': None},
                       {'name': 'branch', 'nodes': [1, 3], 'parent': 'trunk'}]}


def shifted(g, d):
    g = copy.deepcopy(g)
    for n in g['nodes']:
        n[0] += d
    return g


def main():
    T = y_graph()
    r = S.score(T, T)
    check('1 self: found->truth zero', near(r['found_to_truth']['max_rel'], 0, 1e-9) and near(r['found_to_truth']['max_m'], 0, 1e-9))
    check('1 self: truth->found zero', near(r['truth_to_found']['max_rel'], 0, 1e-9))
    check('1 self: topology equal', r['ends']['diff'] == 0 and r['branches']['diff'] == 0 and r['components']['diff'] == 0,
          'ends %s branches %s' % (r['ends'], r['branches']))
    check('1 self: ends 3, branches 1, components 1',
          r['ends']['truth'] == 3 and r['branches']['truth'] == 1 and r['components']['truth'] == 1)
    check('1 self: coverage 1, spurious 0', near(r['chain_coverage']['fraction'], 1, 1e-9) and r['spurious']['length_m'] == 0)
    for f in sorted(glob.glob(os.path.join(HERE, 'out', '*.skel.json'))):
        g = json.load(open(f))
        rr = S.score(g, g)
        ok = (rr['found_to_truth']['max_rel'] < 1e-9 and rr['truth_to_found']['max_rel'] < 1e-9
              and rr['chain_coverage']['fraction'] > 0.999999 and rr['spurious']['length_m'] == 0
              and rr['ends']['diff'] == 0 and rr['components']['diff'] == 0)
        check('1 self on ' + os.path.basename(f), ok)
    # 2: a straight line, shift by half the radius (perpendicular to the line)
    L = {'nodes': [[0, 0, 0, 0.1], [0, 0, 1, 0.1]], 'edges': [[0, 1]], 'chains': [{'name': 'l', 'nodes': [0, 1], 'parent': None}]}
    r = S.score(L, shifted(L, 0.05))
    check('2 shift 0.5 r: mean_rel 0.5', near(r['found_to_truth']['mean_rel'], 0.5, 1e-6), str(r['found_to_truth']))
    check('2 shift 0.5 r: mean_m 0.05, max_m 0.05', near(r['found_to_truth']['mean_m'], 0.05, 1e-9) and near(r['found_to_truth']['max_m'], 0.05, 1e-9))
    check('2 shift 0.5 r: truth->found the same', near(r['truth_to_found']['mean_rel'], 0.5, 1e-6))
    check('2 shift 0.5 r: coverage 1, spurious 0', near(r['chain_coverage']['fraction'], 1, 1e-9) and r['spurious']['length_m'] == 0)
    r = S.score(L, shifted(L, 0.15))
    check('3 shift 1.5 r: coverage 0', near(r['chain_coverage']['fraction'], 0, 1e-9))
    check('3 shift 1.5 r: spurious fraction 1, length 1.0 (+- one step)', near(r['spurious']['fraction'], 1, 1e-9)
          and near(r['spurious']['length_m'], 1.0, 0.03), str(r['spurious']))
    # 4: prune the branch
    P = copy.deepcopy(T)
    P['edges'] = [[0, 1], [1, 2]]
    P['nodes'] = P['nodes'][:3]
    r = S.score(T, P)
    # the branch runs 0.1 m (one radius) from the trunk until x = 0.1, i.e. for 0.1*sqrt(2) of its length
    cov_exp = (1.0 + 0.1 * 2 ** 0.5) / (1.0 + 0.5 ** 0.5)
    check('4 pruned: coverage = (trunk + 0.1*sqrt2 of branch)/total = %.4f' % cov_exp,
          near(r['chain_coverage']['fraction'], cov_exp, 0.01), str(r['chain_coverage']))
    check('4 pruned: trunk coverage 1, branch coverage 0.2 (only its first 0.14 m lies within one radius)',
          near(r['chain_coverage']['per_chain']['trunk'], 1, 1e-9) and near(r['chain_coverage']['per_chain']['branch'], 0.2, 0.02))
    check('4 pruned: ends -1, branches -1', r['ends']['diff'] == -1 and r['branches']['diff'] == -1)
    check('4 pruned: found->truth zero; truth->found max = 0.5 m = 5 radii (the branch tip is 0.5 m from the trunk)',
          near(r['found_to_truth']['max_rel'], 0, 1e-9) and near(r['truth_to_found']['max_m'], 0.5, 1e-9)
          and near(r['truth_to_found']['max_rel'], 5.0, 1e-9), str(r['truth_to_found']))
    # 5: extra twig from the middle node, 0.3 long, along Y (the node keeps degree >= 3)
    E = copy.deepcopy(T)
    E['nodes'].append([0, 0.3, 0.5, 0.1])
    E['edges'].append([1, 4])
    r = S.score(T, E)
    check('5 extra twig: spurious length 0.3 minus 0.1 inside the radius (+- 0.03)', near(r['spurious']['length_m'], 0.2, 0.03), str(r['spurious']))
    check('5 extra twig: one more end, branch count unchanged', r['ends']['diff'] == 1 and r['branches']['diff'] == 0, str(r['ends']))
    # 6: cut in two
    C = copy.deepcopy(T)
    C['edges'] = [[0, 1], [1, 3]]
    r = S.score(T, C)
    check('6 cut: node 2 isolated -> 2 components', r['components']['found'] == 2 and r['components']['truth'] == 1, str(r['components']))
    # 7: duplicated nodes (the branch gets its own copy of the shared node)
    D = copy.deepcopy(T)
    D['nodes'].append(list(D['nodes'][1]))
    D['edges'] = [[0, 1], [1, 2], [4, 3]]
    r = S.score(T, D)
    check('7 duplicate nodes welded: zero distance, same topology', near(r['found_to_truth']['max_m'], 0, 1e-9)
          and r['ends']['diff'] == 0 and r['branches']['diff'] == 0 and r['components']['found'] == 1, str(r['ends']))
    print('\n%s' % ('ALL PASS' if not FAILS else 'FAILED: ' + ', '.join(FAILS)))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
