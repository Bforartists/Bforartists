"""score_all.py - score every <name>.skel.json in a folder against the truth with the shared scorer.

Purpose
    Uses ..\\..\\meshes\\score.py (read-only, system Python).  Truth is out\\<name>.skel.json of the test meshes,
    or <folder>\\<name>.truth.json for transformed variants.  Writes <folder>\\scores.json and prints a table.
Usage: python score_all.py [folder]   (default: out)
"""
import sys
import os
import json

HERE = os.path.dirname(os.path.abspath(__file__))
MESH = os.path.normpath(os.path.join(HERE, '..', '..', 'meshes'))
sys.path.insert(0, MESH)
import score  # noqa: E402


def main():
    d = os.path.join(HERE, sys.argv[1] if len(sys.argv) > 1 else 'out')
    res = {}
    tm = {}
    if os.path.exists(os.path.join(d, 'timing.json')):
        tm = json.load(open(os.path.join(d, 'timing.json')))
    print('%-22s %6s %6s %5s %5s %5s %4s %5s %5s %6s %6s %6s' % (
        'mesh', 'f2t', 'f2tMax', 't2f', 'cov', 'spur', 'comp', 'ends', 'brn', 'nodes', 'time', ''))
    for fn in sorted(os.listdir(d)):
        if not fn.endswith('.skel.json'):
            continue
        name = fn[:-10]
        tp = os.path.join(d, name + '.truth.json')
        if not os.path.exists(tp):
            tp = os.path.join(MESH, 'out', name + '.skel.json')
        truth = json.load(open(tp))
        found = json.load(open(os.path.join(d, fn)))
        if not found['nodes']:
            res[name] = {'empty': True}
            print(name, 'EMPTY')
            continue
        r = score.score(truth, found)
        r['time_s'] = tm.get(name, {}).get('time_total_s')
        r['n_nodes'] = len(found['nodes'])
        res[name] = r
        print('%-22s %6.2f %6.2f %5.2f %5.2f %5.2f %+4d %+3d/%-2d %+3d/%-2d %6d %6.2f' % (
            name, r['found_to_truth']['mean_rel'], r['found_to_truth']['max_rel'], r['truth_to_found']['mean_rel'],
            r['chain_coverage']['fraction'], r['spurious']['fraction'], r['components']['diff'],
            r['ends']['diff'], r['ends']['truth'], r['branches']['diff'], r['branches']['truth'],
            r['n_nodes'], r['time_s'] or 0))
    json.dump(res, open(os.path.join(d, 'scores.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
