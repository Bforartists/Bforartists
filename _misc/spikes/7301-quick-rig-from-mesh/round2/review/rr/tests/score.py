"""score.py - compare a found centre-line graph with the ground-truth graph of a test mesh.

Usage
    python score.py <truth.skel.json> <found.skel.json> [--out result.json] [--quiet]
    (system Python, numpy only).  Prints the result as JSON and writes it if --out is given.
    From Python: score.score(truth_dict, found_dict) -> dict.

Input format (TRACK.md): {"nodes": [[x,y,z,r],...], "edges": [[i,j],...], "chains": [{"name","nodes","parent","path"?}]}
    Metres, world space. Found graphs may leave "chains" out and may leave the radius out (3 numbers per node).
    A node that is not in any edge still counts as a node and as a component.
    Truth chains may carry "path" (every node along the chain); if it is missing "nodes" is used.

Definitions (step = 1 % of the mesh diagonal; diagonal = diagonal of the box that holds all truth nodes
grown by their radii; every graph is sampled by walking along its edges every `step` metres, ends included)
    diag_m, step_m          the diagonal and the step in metres.
    found_to_truth.mean_rel / max_rel   for each sample point on the found graph: distance to the nearest point
                            on the truth graph divided by the truth radius at that nearest point; mean and max.
    found_to_truth.mean_m / max_m       the same distances in metres (not divided).
    truth_to_found.*        the same the other way: samples on truth edges, distance to the nearest found
                            segment, divided by the truth radius at the sample.
                            (Both directions together: a chain that is found but also a branch that is missed
                            show up in different directions.)
    ends.truth / ends.found           number of end points = nodes of degree 1 (after welding nodes closer than 1e-6 m).
    branches.truth / branches.found   number of branch points = nodes of degree 3 or more.
    ends.diff, branches.diff          found minus truth.
    components.truth / found          connected components of all nodes; components.diff = found - truth.
    chain_coverage.fraction           fraction of the truth chain length that lies within one local truth radius
                            of the found graph: samples on the "path" of every truth chain (a shared
                            branch node is counted once per chain that passes it), covered if the distance to
                            the found graph is <= the truth radius at that sample. Without chains the truth
                            edges are used.
    chain_coverage.per_chain          the same fraction for every chain (dict name -> fraction).
    chain_coverage.length_m           total truth chain length sampled, in metres (count * step).
    spurious.length_m       found length (metres) farther than one local truth radius from any truth line.
    spurious.fraction       spurious length divided by the total found length.
    found_length_m, truth_length_m    total edge length of the two graphs (sum of segment lengths).
    A result with an empty found graph reports nulls for the distances and 0 coverage.
"""
import sys
import json
import numpy as np


# ---------------------------------------------------------------------------------------------
def _arr(g):
    nodes = np.array(g['nodes'], float).reshape(-1, len(g['nodes'][0]) if g['nodes'] else 3)
    xyz = nodes[:, :3] if len(nodes) else np.zeros((0, 3))
    rad = nodes[:, 3] if nodes.shape[1] > 3 else np.zeros(len(nodes))
    edges = np.array(g.get('edges', []), int).reshape(-1, 2)
    return xyz, rad, edges


def _weld(xyz, edges, tol=1e-6):
    """merge nodes closer than tol (duplicate nodes from per-chain exports); returns map old->new."""
    if len(xyz) == 0:
        return np.zeros(0, int)
    key = np.round(xyz / tol).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    return inv.reshape(-1)


def _sample_segments(A, B, rA, rB, step):
    """points every `step` along each segment A->B (both ends included). Returns P, R, seg_index"""
    P, R, S = [], [], []
    L = np.linalg.norm(B - A, axis=1)
    for k in range(len(A)):
        n = max(1, int(np.ceil(L[k] / step)))
        t = np.linspace(0, 1, n + 1)
        P.append(A[k] + (B[k] - A[k]) * t[:, None])
        R.append(rA[k] + (rB[k] - rA[k]) * t)
        S.append(np.full(len(t), k))
    if not P:
        return np.zeros((0, 3)), np.zeros(0), np.zeros(0, int)
    return np.vstack(P), np.concatenate(R), np.concatenate(S)


def _nearest(P, A, B, rA, rB):
    """nearest point on segments for each point of P. Returns dist, radius_at_nearest (interpolated)."""
    n = len(P)
    dist = np.full(n, np.inf)
    rad = np.zeros(n)
    if len(A) == 0 or n == 0:
        return dist, rad
    AB = B - A
    L2 = np.maximum((AB ** 2).sum(1), 1e-18)
    chunk = max(1, int(4e6 // max(len(A), 1)))
    for s in range(0, n, chunk):
        Q = P[s:s + chunk]
        AP = Q[:, None, :] - A[None, :, :]
        t = np.clip((AP * AB[None]).sum(2) / L2[None], 0, 1)
        C = A[None] + t[..., None] * AB[None]
        d = np.linalg.norm(Q[:, None, :] - C, axis=2)
        j = d.argmin(1)
        ar = np.arange(len(Q))
        dist[s:s + chunk] = d[ar, j]
        tj = t[ar, j]
        rad[s:s + chunk] = rA[j] + (rB[j] - rA[j]) * tj
    return dist, rad


def _components(n, edges):
    parent = np.arange(n)

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b in edges:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    return len({find(i) for i in range(n)})


def _degrees(n, edges):
    deg = np.zeros(n, int)
    seen = set()
    for a, b in edges:
        if a == b:
            continue
        k = (min(a, b), max(a, b))
        if k in seen:
            continue
        seen.add(k)
        deg[a] += 1
        deg[b] += 1
    return deg


def _graph(g):
    xyz, rad, edges = _arr(g)
    inv = _weld(xyz, edges)
    nn = int(inv.max()) + 1 if len(inv) else 0
    xyz2 = np.zeros((nn, 3))
    rad2 = np.zeros(nn)
    for i, j in enumerate(inv):
        xyz2[j] = xyz[i]
        rad2[j] = max(rad2[j], rad[i])
    e2 = inv[edges] if len(edges) else edges
    e2 = e2[e2[:, 0] != e2[:, 1]] if len(e2) else e2
    return xyz2, rad2, e2


def _stats(x):
    if len(x) == 0:
        return None, None
    return float(np.mean(x)), float(np.max(x))


def score(truth, found):
    tx, tr, te = _graph(truth)
    fx, fr, fe = _graph(found)
    lo = (tx - tr[:, None]).min(0)
    hi = (tx + tr[:, None]).max(0)
    diag = float(np.linalg.norm(hi - lo))
    step = 0.01 * diag
    out = {'diag_m': diag, 'step_m': step}
    # truth samples
    tA, tB = tx[te[:, 0]], tx[te[:, 1]]
    tP, tR, tS = _sample_segments(tA, tB, tr[te[:, 0]], tr[te[:, 1]], step)
    tR = np.maximum(tR, 1e-6)
    fA, fB = fx[fe[:, 0]], fx[fe[:, 1]]
    fP, fR, fS = _sample_segments(fA, fB, fr[fe[:, 0]], fr[fe[:, 1]], step)
    out['truth_length_m'] = float(np.linalg.norm(tB - tA, axis=1).sum())
    out['found_length_m'] = float(np.linalg.norm(fB - fA, axis=1).sum()) if len(fe) else 0.0
    # found -> truth
    d_ft, r_ft = _nearest(fP, tA, tB, tr[te[:, 0]], tr[te[:, 1]])
    r_ft = np.maximum(r_ft, 1e-6)
    rel = d_ft / r_ft
    m, M = _stats(rel)
    mm, MM = _stats(d_ft) if len(d_ft) else (None, None)
    out['found_to_truth'] = {'mean_rel': m, 'max_rel': M, 'mean_m': mm, 'max_m': MM, 'samples': int(len(fP))}
    # truth -> found
    d_tf, _ = _nearest(tP, fA, fB, fr[fe[:, 0]] if len(fe) else fr, fr[fe[:, 1]] if len(fe) else fr)
    rel2 = d_tf / tR
    m2, M2 = _stats(rel2) if np.isfinite(d_tf).all() else (None, None)
    mm2, MM2 = _stats(d_tf) if np.isfinite(d_tf).all() else (None, None)
    out['truth_to_found'] = {'mean_rel': m2, 'max_rel': M2, 'mean_m': mm2, 'max_m': MM2, 'samples': int(len(tP))}
    # topology
    td, fd = _degrees(len(tx), te), _degrees(len(fx), fe)
    out['ends'] = {'truth': int((td == 1).sum()), 'found': int((fd == 1).sum())}
    out['ends']['diff'] = out['ends']['found'] - out['ends']['truth']
    out['branches'] = {'truth': int((td >= 3).sum()), 'found': int((fd >= 3).sum())}
    out['branches']['diff'] = out['branches']['found'] - out['branches']['truth']
    out['components'] = {'truth': _components(len(tx), te), 'found': _components(len(fx), fe)}
    out['components']['diff'] = out['components']['found'] - out['components']['truth']
    # chain coverage
    per, total_cov, total_n = {}, 0, 0
    # nodes of the raw truth graph -> welded index
    inv_t = _weld(*(lambda xyz, rad, e: (xyz, e))(*_arr(truth)))
    chains = truth.get('chains') or []
    sets = []
    if chains:
        for c in chains:
            ids = c.get('path') or c['nodes']
            ids = [int(inv_t[i]) for i in ids]
            if c.get('closed') or (len(ids) > 2 and ids[0] == ids[-1]):
                pass
            sets.append((c['name'], ids))
    else:
        sets.append(('graph', None))
    for name, ids in sets:
        if ids is None:
            P, R, cnt = tP, tR, len(tP)
        else:
            if len(ids) < 2:
                continue
            idx = np.array(ids)
            P, R, _ = _sample_segments(tx[idx[:-1]], tx[idx[1:]], tr[idx[:-1]], tr[idx[1:]], step)
            R = np.maximum(R, 1e-6)
        if len(fe):
            d, _ = _nearest(P, fA, fB, fr[fe[:, 0]], fr[fe[:, 1]])
            cov = int((d <= R).sum())
        else:
            cov = 0
        per[name] = cov / max(len(P), 1)
        total_cov += cov
        total_n += len(P)
    out['chain_coverage'] = {'fraction': total_cov / max(total_n, 1), 'per_chain': per,
                             'length_m': total_n * step}
    # spurious
    if len(fP):
        sp = d_ft > r_ft
        out['spurious'] = {'length_m': float(sp.sum() * step),
                           'fraction': float(sp.sum() / len(fP))}
    else:
        out['spurious'] = {'length_m': 0.0, 'fraction': 0.0}
    return out


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    outp = None
    if '--out' in argv:
        outp = argv[argv.index('--out') + 1]
        args = [a for a in args if a != outp]
    truth = json.load(open(args[0]))
    found = json.load(open(args[1]))
    res = score(truth, found)
    if outp:
        json.dump(res, open(outp, 'w'), indent=1)
    if '--quiet' not in argv:
        print(json.dumps(res, indent=1))
    return res


if __name__ == '__main__':
    main(sys.argv[1:])
