"""score_all.py - scores every <name><tag>.skel.json in an out folder against the ground truth with ../../meshes/score.py.
Usage: python score_all.py OUTDIR [TAG] [name,name]   -> OUTDIR/scores<TAG>.json and a printed table."""
import sys, os, json
sys.path.insert(0, '" + os.environ.get("RIG_WORK", ".") + "/wp_l_quickrig/meshes')
import score
M = '" + os.environ.get("RIG_WORK", ".") + "/wp_l_quickrig/meshes/out'
out = sys.argv[1]; tag = sys.argv[2] if len(sys.argv) > 2 else ''
names = sys.argv[3].split(',') if len(sys.argv) > 3 else list(json.load(open(M + '/manifest.json')).keys())
tp = os.path.join(out, 'timing%s.json' % tag)
timing = json.load(open(tp)) if os.path.exists(tp) else {}
res = {}
print('%-20s %6s %5s %5s %5s %5s %5s %6s %6s %6s %5s' % ('mesh', 'sec', 'cmp', 'end', 'brn', 'cov', 'f>t', 't>f', 'spur', 'nodes', 'h(mm)'))
for n in names:
    f = os.path.join(out, '%s%s.skel.json' % (n, tag))
    if not os.path.exists(f):
        continue
    r = score.score(json.load(open(M + '/%s.skel.json' % n)), json.load(open(f)))
    res[n] = r
    t = timing.get(n, {})
    h = (t.get('stats') or {}).get('h', 0) * 1000
    print('%-20s %6.2f %2d/%-2d %2d/%-2d %2d/%-2d %5.2f %5.2f %6.2f %6.2f %6d %5.1f' % (
        n, t.get('seconds', 0), r['components']['found'], r['components']['truth'], r['ends']['found'], r['ends']['truth'],
        r['branches']['found'], r['branches']['truth'], r['chain_coverage']['fraction'],
        r['found_to_truth']['mean_rel'] or -1, r['truth_to_found']['mean_rel'] or -1, r['spurious']['fraction'] if False else r['spurious']['fraction'], t.get('nodes', 0), h))
json.dump(res, open(os.path.join(out, 'scores%s.json' % tag), 'w'), indent=1)
