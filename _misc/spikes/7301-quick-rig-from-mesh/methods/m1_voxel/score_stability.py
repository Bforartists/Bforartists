"""score_stability.py - scores stab/<name>__<variant>.skel.json against the transformed truth, next to the plain run.
Usage: python score_stability.py [stabdir] -> prints the table, writes stabdir/stability.json"""
import sys, os, json, glob
sys.path.insert(0, '" + os.environ.get("RIG_WORK", ".") + "/wp_l_quickrig/meshes')
import score
d = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stab')
base = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out', 'scores.json')))
rows = {}
names = sorted({os.path.basename(f).split('__')[0] for f in glob.glob(d + '/*__*.skel.json')})
print('%-14s %-9s %6s %9s %9s %5s %5s %5s %5s' % ('mesh', 'variant', 'sec', 'ends f/t', 'brn f/t', 'cmp', 'cov', 'f>t', 't>f'))
for n in names:
    b = base[n]
    print('%-14s %-9s %6s %4d/%-4d %4d/%-4d %5d %5.2f %5.2f %5.2f' % (n, 'plain', '', b['ends']['found'], b['ends']['truth'], b['branches']['found'], b['branches']['truth'], b['components']['found'], b['chain_coverage']['fraction'], b['found_to_truth']['mean_rel'], b['truth_to_found']['mean_rel']))
    for v in ('rot37', 'scale0.1', 'scale10', 'retri', 'retri_flip', 'subdiv'):
        p = os.path.join(d, '%s__%s' % (n, v))
        if not os.path.exists(p + '.skel.json'):
            continue
        r = score.score(json.load(open(p + '.truth.json')), json.load(open(p + '.skel.json')))
        m = json.load(open(p + '.meta.json'))
        rows[n + '__' + v] = dict(r, seconds=m['seconds'], h=m['stats']['h'])
        print('%-14s %-9s %6.2f %4d/%-4d %4d/%-4d %5d %5.2f %5.2f %5.2f' % (n, v, m['seconds'], r['ends']['found'], r['ends']['truth'], r['branches']['found'], r['branches']['truth'], r['components']['found'], r['chain_coverage']['fraction'], r['found_to_truth']['mean_rel'], r['truth_to_found']['mean_rel']))
json.dump(rows, open(os.path.join(d, 'stability.json'), 'w'), indent=1)
