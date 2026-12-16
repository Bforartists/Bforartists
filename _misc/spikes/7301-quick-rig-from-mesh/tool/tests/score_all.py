"""score_all.py - R1 and R2 tables from results/<tag>/*.json (system Python, numpy).
R1  centre-line verdict as in the review (rule of verdicts.py applied to the cleaned graph = tree after junction placement), plus the
    joint-placement measure: for every truth chain that starts on another chain, distance from its truth start to the nearest found
    branch point (a joint of the rig where three or more bones meet), in truth radii at that start: median, max, share within 1 radius.
R2  chains: found chains and bones against the truth chains and the artist's bones.
Usage: python score_all.py <tag> [<tag2> ...] -> results/<tag>/scores.json and prints a table"""
import sys, os, json
import numpy as np
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H)
import score as S
import chains_verdict as CV
W = os.path.normpath(os.path.join(H, '..'))
S1 = os.path.normpath(os.path.join(W, '..'))
TD = {'orig': os.path.join(S1, 'meshes', 'out'), 'heldout': os.path.join(S1, 'methods', 'review', 'heldout', 'out')}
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
        deg[a] = deg.get(a, 0) + 1
        deg[b] = deg.get(b, 0) + 1
    return np.array([sk['nodes'][i][:3] for i, d in deg.items() if d >= 3]).reshape(-1, 3)


def joint_error(truth, sk):
    """distance truth chain start -> nearest found branch point, truth radii. Truth chains without parent are skipped."""
    tn = np.array(truth['nodes'])
    bp = branch_points(sk)
    tdeg = {}
    for a, b in truth['edges']:
        tdeg[a] = tdeg.get(a, 0) + 1
        tdeg[b] = tdeg.get(b, 0) + 1
    errs = []
    for c in truth.get('chains', []):
        if c.get('parent') is None or tdeg.get(c['nodes'][0], 0) < 3:
            continue        # only truth starts that are real branch points of the truth graph (a rod joint in a straight line is not one)
        s = tn[c['nodes'][0]]
        r = max(float(s[3]), 1e-6)
        if len(bp) == 0:
            errs.append(99.0)
            continue
        errs.append(float(np.linalg.norm(bp - s[:3], axis=1).min() / r))
    return errs


def one(tag, n, setname):
    res = json.load(open(os.path.join(W, 'results', tag, n + '.json')))
    truth = json.load(open(os.path.join(TD[setname], n + '.skel.json')))
    a = CV.analyse(truth, res['skel_clean'], 0.5, None)
    v, extra = verdict(a, truth)
    je = joint_error(truth, res['rig_graph'])
    nchain = sum(len(c) for c in res['chains'])
    nbones = len(res['bones'])
    tch = truth.get('chains', [])
    art_bones = sum(len(c['nodes']) - 1 for c in tch)
    return {'verdict': v, 'extra': extra, 'misses': a['misses'], 'coverage': a['coverage'], 'ends': a['ends'], 'comp_diff': a['components_diff'],
            'f2t': a['f2t'], 't2f': a['t2f'], 'joint_err': je, 'joint_med': float(np.median(je)) if je else None,
            'joint_max': float(max(je)) if je else None, 'joint_within1': float(np.mean(np.array(je) <= 1.0)) if je else None,
            'chains': nchain, 'truth_chains': len(tch), 'bones': nbones, 'artist_bones': art_bones, 'method': res['info'].get('method'),
            'time_total': res['timing'].get('total'), 'pieces': len(res['chains'])}


def main():
    for tag in sys.argv[1:]:
        rd = os.path.join(W, 'results', tag)
        out = {}
        cnt = {'good': 0, 'usable': 0, 'unusable': 0}
        print('tag', tag)
        print('%-22s %-9s %-4s %-10s %-7s %-6s %-12s %-14s %-6s' % ('mesh', 'method', 'cov', 'ends f/t', 'verdict', 'extra', 'chains f/t', 'bones f/artist', 'joint med/max/<=1'))
        for f in sorted(os.listdir(rd)):
            if not f.endswith('.json') or f == 'scores.json':
                continue
            n = f[:-5]
            setname = 'orig' if os.path.exists(os.path.join(TD['orig'], n + '.skel.json')) else 'heldout'
            r = one(tag, n, setname)
            out[n] = r
            cnt[r['verdict']] += 1
            print('%-22s %-9s %.2f %3d/%-3d %-9s %-6d %3d/%-3d %5d/%-5d   %s' % (
                n, r['method'], r['coverage'], r['ends'][0], r['ends'][1], r['verdict'], r['extra'], r['chains'], r['truth_chains'], r['bones'], r['artist_bones'],
                '-' if r['joint_med'] is None else '%.2f/%.2f/%.2f' % (r['joint_med'], r['joint_max'], r['joint_within1'])))
        out['_counts'] = cnt
        print('good/usable/unusable', cnt['good'], cnt['usable'], cnt['unusable'])
        json.dump(out, open(os.path.join(rd, 'scores.json'), 'w'), indent=1)


main()
