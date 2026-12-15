"""chains_verdict.py - from a centre-line graph to bone chains, and the rigger's clean-up count (system Python).

For every mesh and result folder:
  chain builder  split the graph at nodes of degree != 2 (cycles without such a node are cut at one node), each
                 piece is one chain; simplify each chain with Douglas-Peucker to a tolerance of TOL x the mean node
                 radius of the chain (TOL = 0.5 by default); bones = segments left.  The same builder is run on the
                 TRUTH graph so the counts compare like with like; the artist's truth `chains` bones are listed too.
  deletes        found chains that a rigger would delete: more than half of their length is farther than one truth
                 radius from every truth line (spurs, sheet fill, hairs).
  misses         truth chains whose coverage (shared scorer, per chain) is below 0.5: a limb the rigger must add.
  junctions      for every truth branch point, distance to the nearest found branch point in truth radii (median).
  radius         found radius / truth radius at the nearest truth point, nodes within one truth radius of the truth,
                 flat (sheet) truth nodes left out: median and share within 25 %.
  verdict        good: no miss, at most 2 deletes, one component per truth component;
                 usable after clean-up: at most 1 miss of a short chain and at most 8 deletes, components may be
                 off by up to 2 (joins are quick);  unusable: anything else.  (Rule written before looking at the
                 per-mesh numbers; the pictures can override it, overrides are listed in REVIEW.md.)
Usage: python chains_verdict.py <orig|heldout> <label=dir> ... [--tol 0.5] [--out file.json]
"""
import sys, os, json
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import score_copy as S

SETS = {'orig': '../../../meshes/out', 'heldout': '../../methods/review/heldout/out'}


def graph(g):
    xyz, rad, e = S._graph(g)
    return xyz, rad, e


def split_chains(n, edges):
    adj = [[] for _ in range(n)]
    for a, b in edges:
        adj[a].append(b); adj[b].append(a)
    deg = np.array([len(x) for x in adj])
    used = set()
    chains = []
    for s in range(n):
        if deg[s] == 2 or deg[s] == 0:
            continue
        for t in adj[s]:
            k = (min(s, t), max(s, t))
            if k in used:
                continue
            path = [s, t]; used.add(k)
            prev, cur = s, t
            while deg[cur] == 2:
                nx = adj[cur][0] if adj[cur][0] != prev else adj[cur][1]
                k = (min(cur, nx), max(cur, nx))
                if k in used:
                    break
                used.add(k); path.append(nx); prev, cur = cur, nx
            chains.append(path)
    # pure cycles (all degree 2)
    for s in range(n):
        for t in adj[s]:
            k = (min(s, t), max(s, t))
            if k in used:
                continue
            path = [s, t]; used.add(k); prev, cur = s, t
            while cur != s:
                nx = adj[cur][0] if adj[cur][0] != prev else adj[cur][1]
                k = (min(cur, nx), max(cur, nx))
                if k in used:
                    break
                used.add(k); path.append(nx); prev, cur = cur, nx
            chains.append(path)
    return chains, deg


def dp(P, tol):
    """Douglas-Peucker: indices kept"""
    if len(P) <= 2:
        return [0, len(P) - 1]
    a, b = P[0], P[-1]
    ab = b - a
    L2 = max(float(ab @ ab), 1e-18)
    t = np.clip(((P - a) @ ab) / L2, 0, 1)
    d = np.linalg.norm(P - (a + t[:, None] * ab), axis=1)
    i = int(d.argmax())
    if d[i] <= tol:
        return [0, len(P) - 1]
    left = dp(P[:i + 1], tol)
    right = dp(P[i:], tol)
    return left[:-1] + [x + i for x in right]


def build(xyz, rad, e, tol):
    chains, deg = split_chains(len(xyz), e)
    bones, lens = 0, []
    out = []
    for c in chains:
        P = xyz[c]
        r = max(float(np.mean(rad[c])), 1e-9) if rad is not None else 0
        keep = dp(P, tol * r)
        bones += len(keep) - 1
        L = float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum())
        lens.append(L)
        out.append({'nodes': c, 'bones': len(keep) - 1, 'length': L})
    return out, bones, deg


def analyse(truth, found, tol, flat):
    tx, tr, te = graph(truth)
    fx, fr, fe = graph(found)
    sc = S.score(truth, found)
    tch, tbones, tdeg = build(tx, tr, te, tol)
    fch, fbones, fdeg = build(fx, fr, fe, tol) if len(fe) else ([], 0, np.zeros(len(fx), int))
    tA, tB = tx[te[:, 0]], tx[te[:, 1]]
    deletes, del_len = 0, 0.0
    for c in fch:
        P = fx[c['nodes']]
        # sample the chain
        pts = []
        for a, b in zip(P[:-1], P[1:]):
            n = max(1, int(np.ceil(np.linalg.norm(b - a) / sc['step_m'])))
            pts.append(a + (b - a) * np.linspace(0, 1, n + 1)[:, None])
        Q = np.vstack(pts)
        d, r = S._nearest(Q, tA, tB, tr[te[:, 0]], tr[te[:, 1]])
        if (d > np.maximum(r, 1e-6)).mean() > 0.5:
            deletes += 1; del_len += c['length']
    per = sc['chain_coverage']['per_chain']
    tchains = truth.get('chains') or []
    misses = [k for k, v in per.items() if v < 0.5]
    art_bones = sum(len(c['nodes']) - 1 for c in tchains)
    # junctions
    tj = np.where(tdeg >= 3)[0]
    fj = np.where(fdeg >= 3)[0]
    jerr = []
    for j in tj:
        if len(fj):
            jerr.append(float(np.linalg.norm(fx[fj] - tx[j], axis=1).min() / max(tr[j], 1e-6)))
    # radius
    flat_ids = set(truth.get('flat_nodes', []))
    tflat = np.zeros(len(tx), bool)
    inv = S._weld(np.array(truth['nodes'])[:, :3], None)
    for i in flat_ids:
        tflat[inv[i]] = True
    rr = []
    if len(fx) and found['nodes'] and len(found['nodes'][0]) > 3:
        d, r = S._nearest(fx, tA, tB, tr[te[:, 0]], tr[te[:, 1]])
        # flat test: nearest truth node flat
        near_node = np.array([int(np.linalg.norm(tx - p, axis=1).argmin()) for p in fx])
        ok = (d <= r) & ~tflat[near_node] & (r > 0)
        rr = (fr[ok] / r[ok]).tolist()
    comp_diff = sc['components']['diff']
    short_miss = all(v >= 0.2 for k, v in per.items() if v < 0.5) if misses else True
    if not misses and deletes <= 2 and comp_diff == 0:
        verdict = 'good'
    elif len(misses) <= 1 and short_miss and deletes <= 8 and abs(comp_diff) <= 2:
        verdict = 'usable'
    else:
        verdict = 'unusable'
    return {'found_chains': len(fch), 'found_bones': fbones, 'truth_graph_chains': len(tch), 'truth_graph_bones': tbones,
            'artist_chains': len(tchains), 'artist_bones': art_bones, 'deletes': deletes, 'deleted_length_m': del_len,
            'misses': misses, 'coverage': sc['chain_coverage']['fraction'], 'components_diff': comp_diff,
            'ends': [sc['ends']['found'], sc['ends']['truth']], 'branches': [sc['branches']['found'], sc['branches']['truth']],
            'f2t': sc['found_to_truth']['mean_rel'], 't2f': sc['truth_to_found']['mean_rel'], 'spurious': sc['spurious']['fraction'],
            'junction_err_median_r': float(np.median(jerr)) if jerr else None, 'junction_err_max_r': float(np.max(jerr)) if jerr else None,
            'found_branch_points': int(len(fj)), 'truth_branch_points': int(len(tj)),
            'radius_ratio_median': float(np.median(rr)) if len(rr) else None,
            'radius_within25': float(np.mean(np.abs(np.array(rr) - 1) <= 0.25)) if len(rr) else None,
            'nodes': len(fx), 'node_spacing_median_r': None, 'verdict': verdict}


def main():
    a = sys.argv[1:]
    tol = 0.5
    out = None
    if '--tol' in a:
        i = a.index('--tol'); tol = float(a[i + 1]); a = a[:i] + a[i + 2:]
    if '--out' in a:
        i = a.index('--out'); out = a[i + 1]; a = a[:i] + a[i + 2:]
    setname = a[0]
    tdir = os.path.normpath(os.path.join(HERE, SETS[setname]))
    names = list(json.load(open(os.path.join(tdir, 'manifest.json'))).keys())
    res = {}
    for arg in a[1:]:
        lab, d = arg.split('=', 1)
        res[lab] = {}
        for n in names:
            p = os.path.join(d, n + '.skel.json')
            if not os.path.exists(p):
                continue
            truth = json.load(open(os.path.join(tdir, n + '.skel.json')))
            found = json.load(open(p))
            r = analyse(truth, found, tol, None)
            res[lab][n] = r
            print('%-5s %-20s %-8s cov %.2f del %2d miss %d comp %+d ends %d/%d chains %d bones %d (truth graph %d/%d, artist %d/%d) junc %s rad %s' % (
                lab, n, r['verdict'], r['coverage'], r['deletes'], len(r['misses']), r['components_diff'], r['ends'][0], r['ends'][1],
                r['found_chains'], r['found_bones'], r['truth_graph_chains'], r['truth_graph_bones'], r['artist_chains'], r['artist_bones'],
                None if r['junction_err_median_r'] is None else round(r['junction_err_median_r'], 2),
                None if r['radius_ratio_median'] is None else round(r['radius_ratio_median'], 2)), flush=True)
    if out:
        json.dump(res, open(out, 'w'), indent=1)


if __name__ == '__main__':
    main()
