"""claims_weights.py - m3's "vertex-to-node map gives weights for free": the record's measure, and two baselines
that need no map (system Python).
same_chain(x) = share of vertices whose truth chain (nearest truth chain to the vertex) equals the truth chain nearest
to x, where x is (a) the node the vertex collapsed into (m3's map, from the review re-run), (b) the nearest found node,
(c) the nearest point on the nearest found edge.  (b) and (c) are also computed for m1 and m2 graphs.
Output: claims/weights.json
"""
import json, os, sys
import numpy as np
R = os.path.dirname(os.path.abspath(__file__))
MESH = os.path.normpath(os.path.join(R, '..', '..', 'meshes'))
names = ['tentacle', 'balloon_dog', 'octopus', 'glove_hand', 'teddy_biped', 'duck_rubber']


def chain_points(t):
    T = np.array(t['nodes'])[:, :3]
    pts, lab = [], []
    for ci, c in enumerate(t['chains']):
        ids = c.get('path') or c['nodes']
        for a, b in zip(ids[:-1], ids[1:]):
            for s in np.linspace(0, 1, 8):
                pts.append(T[a] + (T[b] - T[a]) * s); lab.append(ci)
    return np.array(pts), np.array(lab)


def nearest_lab(P, pts, lab):
    out = np.empty(len(P), int)
    for s in range(0, len(P), 2000):
        d = ((P[s:s + 2000, None, :] - pts[None]) ** 2).sum(2); out[s:s + 2000] = lab[d.argmin(1)]
    return out


def nearest_node(P, N):
    out = np.empty(len(P), int)
    for s in range(0, len(P), 2000):
        out[s:s + 2000] = ((P[s:s + 2000, None, :] - N[None]) ** 2).sum(2).argmin(1)
    return out


def nearest_on_edges(P, N, E):
    A, B = N[E[:, 0]], N[E[:, 1]]
    AB = B - A; L2 = np.maximum((AB ** 2).sum(1), 1e-18)
    out = np.empty((len(P), 3))
    for s in range(0, len(P), 500):
        Q = P[s:s + 500]
        t = np.clip(((Q[:, None] - A[None]) * AB[None]).sum(2) / L2[None], 0, 1)
        C = A[None] + t[..., None] * AB[None]
        d = ((Q[:, None] - C) ** 2).sum(2)
        j = d.argmin(1)
        out[s:s + 500] = C[np.arange(len(Q)), j]
    return out


res = {}
for n in names:
    d = np.load(os.path.join(MESH, 'dump', n + '.npz')); V = d['V'].astype(float)
    t = json.load(open(os.path.join(MESH, 'out', n + '.skel.json')))
    pts, lab = chain_points(t)
    cv = nearest_lab(V, pts, lab)
    res[n] = {}
    for m in ('m1', 'm2', 'm3'):
        g = json.load(open(os.path.join(R, 'rerun', m, n + '.skel.json')))
        N = np.array(g['nodes'])[:, :3]; E = np.array(g['edges'])
        r = {}
        if m == 'm3':
            vn = np.load(os.path.join(R, 'rerun', m, n + '.vertex_node.npy'))
            ok = vn >= 0
            r['map'] = float((nearest_lab(N[vn[ok]], pts, lab) == cv[ok]).mean())
            r['map_is_nearest_node'] = float((nearest_node(V[ok], N) == vn[ok]).mean())
        r['nearest_node'] = float((nearest_lab(N[nearest_node(V, N)], pts, lab) == cv).mean())
        r['nearest_edge_point'] = float((nearest_lab(nearest_on_edges(V, N, E), pts, lab) == cv).mean())
        res[n][m] = r
    print(n, json.dumps(res[n]))
os.makedirs(os.path.join(R, 'claims'), exist_ok=True)
json.dump(res, open(os.path.join(R, 'claims', 'weights.json'), 'w'), indent=1)
