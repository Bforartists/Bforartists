"""rv_score.py TAG [TAG...] - verdict per mesh with the stage 1 rule (copy of the builder's score_all.verdict, unchanged rule) on review results
(results/<tag>/<mesh>.json from rv_chains.py), plus joint error and counts. Plain python. Writes results/<tag>/scores.json."""
import sys, os, json
import numpy as np
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import chains_verdict_copy as CV
REV = os.path.normpath(os.path.join(H, '..'))
QR = '" + os.environ.get("RIG_WORK", ".") + "/wp_l_quickrig'
TD = [os.path.join(QR, 'meshes', 'out'), os.path.join(QR, 'methods', 'review', 'heldout', 'out'), os.path.join(QR, '7301_quick_rig', 'review', 'newshapes', 'out'), os.path.join(QR, '7301_round2', 'newshapes2', 'out'), os.path.join(QR, '7301_round2', 'review', 'heldout3', 'out')]
MINOR = ('ear_', 'fin_', 'head')


def verdict(a, truth):
    ends_extra = max(0, a['ends'][0] - a['ends'][1])
    extra = max(a['deletes'], ends_extra)
    main_miss = [m for m in a['misses'] if not m.startswith(MINOR)]
    nch = len(truth.get('chains') or [])
    if not a['misses'] and extra <= 2 and a['components_diff'] == 0:
        return 'good', extra
    if not main_miss and extra <= max(8, nch // 2) and abs(a['components_diff']) <= 2:
        return 'usable', extra
    return 'unusable', extra


def branch_points(sk):
    deg = {}
    for a, b in sk['edges']:
        deg[a] = deg.get(a, 0) + 1; deg[b] = deg.get(b, 0) + 1
    return np.array([sk['nodes'][i][:3] for i, d in deg.items() if d >= 3]).reshape(-1, 3)


def joint_error(truth, sk):
    tn = np.array(truth['nodes']); bp = branch_points(sk); tdeg = {}
    for a, b in truth['edges']:
        tdeg[a] = tdeg.get(a, 0) + 1; tdeg[b] = tdeg.get(b, 0) + 1
    errs = []
    for c in truth.get('chains', []):
        if c.get('parent') is None or tdeg.get(c['nodes'][0], 0) < 3:
            continue
        s = tn[c['nodes'][0]]; r = max(float(s[3]), 1e-6)
        errs.append(99.0 if len(bp) == 0 else float(np.linalg.norm(bp - s[:3], axis=1).min() / r))
    return errs


for tag in sys.argv[1:]:
    rd = os.path.join(REV, 'results', tag); out = {}; cnt = {'good': 0, 'usable': 0, 'unusable': 0}
    print('tag', tag)
    for f in sorted(os.listdir(rd)):
        if not f.endswith('.json') or f == 'scores.json':
            continue
        n = f[:-5]
        res = json.load(open(os.path.join(rd, f)))
        tp = [os.path.join(d, n + '.skel.json') for d in TD if os.path.exists(os.path.join(d, n + '.skel.json'))][0]
        truth = json.load(open(tp))
        a = CV.analyse(truth, res['skel_clean'], 0.5, None)
        v, extra = verdict(a, truth)
        je = joint_error(truth, res['rig_graph'])
        out[n] = {'verdict': v, 'extra': extra, 'misses': a['misses'], 'coverage': a['coverage'], 'ends': a['ends'], 'method': res['method'],
                  'joint_med': float(np.median(je)) if je else None, 'joint_max': float(max(je)) if je else None, 'bones': res['nbones'],
                  'truth_bones': res['truth_bones'], 'chains': res['nchains'], 'truth_chains': res['truth_chains'], 'auto': res.get('auto')}
        cnt[v] += 1
        au = res.get('auto') or {}
        print('%-20s %-5s cov %.2f ends %3d/%-3d %-8s extra %2d miss %-30s joint %s  bones %3d/%-3d auto(ends c %s v %s)' % (
            n, res['method'], a['coverage'], a['ends'][0], a['ends'][1], v, extra, ','.join(a['misses'])[:30],
            '-' if not je else '%.2f/%.2f' % (np.median(je), max(je)), res['nbones'], res['truth_bones'], au.get('ends_contract'), au.get('ends_voxel')))
    out['_counts'] = cnt
    print('good/usable/unusable', cnt['good'], cnt['usable'], cnt['unusable'])
    json.dump(out, open(os.path.join(rd, 'scores.json'), 'w'), indent=1)
