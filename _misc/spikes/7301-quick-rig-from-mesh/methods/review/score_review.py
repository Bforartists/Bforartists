"""score_review.py - score result folders against the truth with the shared scorer (copy: score.py).
Usage: python score_review.py <set: orig|heldout> <label=dir> ...   -> <dir>/scores.json for every folder
"""
import sys, os, json
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import score as S

SETS = {'orig': '../../meshes/out', 'heldout': 'heldout/out'}


def main():
    setname = sys.argv[1]
    tdir = os.path.normpath(os.path.join(HERE, SETS[setname]))
    names = list(json.load(open(os.path.join(tdir, 'manifest.json'))).keys())
    for arg in sys.argv[2:]:
        lab, d = arg.split('=', 1)
        res = {}
        for n in names:
            p = os.path.join(d, n + '.skel.json')
            if not os.path.exists(p):
                continue
            truth = json.load(open(os.path.join(tdir, n + '.skel.json')))
            found = json.load(open(p))
            r = S.score(truth, found)
            r.pop('chain_coverage', None) if False else None
            res[n] = r
            print('%-6s %-20s cov %.2f f2t %.2f t2f %.2f spur %.2f ends %d/%d br %d/%d comp %d' % (
                lab, n, r['chain_coverage']['fraction'], r['found_to_truth']['mean_rel'] or -1,
                r['truth_to_found']['mean_rel'] or -1, r['spurious']['fraction'], r['ends']['found'], r['ends']['truth'],
                r['branches']['found'], r['branches']['truth'], r['components']['found']), flush=True)
        json.dump(res, open(os.path.join(d, 'scores.json'), 'w'), indent=1)


main()
