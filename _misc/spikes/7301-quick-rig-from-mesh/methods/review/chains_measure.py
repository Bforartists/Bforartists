"""chains_measure.py - step 6 of the review: how easily does each graph become few, sensible bone chains?
Meshes: tree_bare, duck_rubber, octopus, teddy_biped (+ any extra folders given). System Python.
Builder (chains_verdict.build): split at nodes of degree != 2, Douglas-Peucker per chain to TOL x mean chain radius.
Measures per graph: chains, bones at TOL 0.25 / 0.5 / 1.0, tiny chains (shorter than 2 mean radii: noise a rigger
deletes), node spacing (median edge length / node radius), jitter (median turn angle at degree-2 nodes, degrees),
junction error (median and max distance truth branch point -> nearest found branch point, truth radii), radius ratio.
Usage: python chains_measure.py <label=dir> ...   -> chains/chains_measure.json
"""
import sys, os, json
import numpy as np
sys.dont_write_bytecode = True
R = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, R)
import score as S
import chains_verdict as CV
T = os.path.normpath(os.path.join(R, '..', '..', 'meshes', 'out'))
NAMES = ['tree_bare', 'duck_rubber', 'octopus', 'teddy_biped']


def measure(g, truth):
    x, r, e = S._graph(g)
    if r.max() <= 0:
        r = np.full(len(x), 1e-3)
    out = {}
    for tol in (0.25, 0.5, 1.0):
        ch, bones, deg = CV.build(x, r, e, tol)
        out['bones_tol%.2f' % tol] = bones
    ch, bones, deg = CV.build(x, r, e, 0.5)
    out['chains'] = len(ch)
    out['tiny_chains'] = int(sum(1 for c in ch if c['length'] < 2 * np.mean(r[c['nodes']])))
    L = np.linalg.norm(x[e[:, 0]] - x[e[:, 1]], axis=1)
    rm = np.maximum((r[e[:, 0]] + r[e[:, 1]]) / 2, 1e-9)
    out['spacing_median_r'] = float(np.median(L / rm))
    adj = [[] for _ in range(len(x))]
    for a, b in e:
        adj[a].append(b); adj[b].append(a)
    ang = []
    for i in range(len(x)):
        if len(adj[i]) == 2:
            u = x[i] - x[adj[i][0]]; v = x[adj[i][1]] - x[i]
            nu, nv = np.linalg.norm(u), np.linalg.norm(v)
            if nu > 0 and nv > 0:
                ang.append(np.degrees(np.arccos(np.clip(u @ v / nu / nv, -1, 1))))
    out['jitter_median_deg'] = float(np.median(ang)) if ang else None
    a = CV.analyse(truth, g, 0.5, None)
    out.update({k: a[k] for k in ('junction_err_median_r', 'junction_err_max_r', 'found_branch_points', 'truth_branch_points',
                                  'radius_ratio_median', 'radius_within25', 'artist_chains', 'artist_bones', 'deletes', 'misses')})
    return out


def main():
    res = {}
    cols = [a.split('=', 1) for a in sys.argv[1:]]
    for n in NAMES:
        truth = json.load(open(os.path.join(T, n + '.skel.json')))
        res[n] = {'truth_graph': measure(truth, truth)}
        for lab, d in cols:
            res[n][lab] = measure(json.load(open(os.path.join(d, n + '.skel.json'))), truth)
        for k, v in res[n].items():
            print('%-12s %-11s chains %4d tiny %3d bones(.25/.5/1) %4d %4d %4d  spacing %.2f r  jitter %s  junc med %s max %s  rad %s (%s within 25%%)  artist %d chains %d bones' % (
                n, k, v['chains'], v['tiny_chains'], v['bones_tol0.25'], v['bones_tol0.50'], v['bones_tol1.00'], v['spacing_median_r'],
                None if v['jitter_median_deg'] is None else round(v['jitter_median_deg'], 1),
                None if v['junction_err_median_r'] is None else round(v['junction_err_median_r'], 2),
                None if v['junction_err_max_r'] is None else round(v['junction_err_max_r'], 2),
                None if v['radius_ratio_median'] is None else round(v['radius_ratio_median'], 2),
                None if v['radius_within25'] is None else round(v['radius_within25'], 2), v['artist_chains'], v['artist_bones']))
    os.makedirs(os.path.join(R, 'chains'), exist_ok=True)
    json.dump(res, open(os.path.join(R, 'chains', 'chains_measure.json'), 'w'), indent=1)


main()
