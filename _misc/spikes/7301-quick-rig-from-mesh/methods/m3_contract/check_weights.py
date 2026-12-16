"""check_weights.py - does the vertex -> node map give skin weights for free? (system Python)
For each mesh: run skeletonize_arrays (defaults) on the dump arrays; for every vertex compare
(a) the chain of the TRUTH graph nearest to the vertex with (b) the truth chain nearest to the graph node the vertex was mapped to.
Also: fraction of vertices whose mapped node is also the closest found node to the vertex.
Prints agreement fractions; writes out/weights_check.json."""
import sys, os, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import skeletonize as sk
M = os.path.join(HERE, '..', '..', 'meshes')
out = {}
for name in sys.argv[1:]:
    d = np.load(os.path.join(M, 'dump', name + '.npz')); V = d['V'].astype(float); F = d['F'].astype(np.int64)
    r = sk.skeletonize_arrays(V, F); vn = r['vertex_node']; N = np.array(r['nodes'])[:, :3]
    t = json.load(open(os.path.join(M, 'out', name + '.skel.json'))); T = np.array(t['nodes'])[:, :3]
    # chain polylines sampled densely
    pts, lab = [], []
    for ci, c in enumerate(t['chains']):
        ids = c.get('path') or c['nodes']
        for a, b in zip(ids[:-1], ids[1:]):
            for s in np.linspace(0, 1, 8):
                pts.append(T[a] + (T[b] - T[a]) * s); lab.append(ci)
    pts = np.array(pts); lab = np.array(lab)
    def nearest_chain(P):
        out = np.empty(len(P), int)
        for s in range(0, len(P), 2000):
            dd = ((P[s:s + 2000, None, :] - pts[None]) ** 2).sum(2); out[s:s + 2000] = lab[dd.argmin(1)]
        return out
    ok = vn >= 0
    cv = nearest_chain(V[ok]); cn = nearest_chain(N[vn[ok]])
    # nearest found node
    nn = np.empty(ok.sum(), int); Vo = V[ok]
    for s in range(0, len(Vo), 2000):
        nn[s:s + 2000] = ((Vo[s:s + 2000, None, :] - N[None]) ** 2).sum(2).argmin(1)
    out[name] = {'same_chain': float((cv == cn).mean()), 'mapped_is_nearest_node': float((nn == vn[ok]).mean()), 'vertices': int(ok.sum()), 'nodes': len(N)}
    print(name, out[name])
json.dump(out, open(os.path.join(HERE, 'out', 'weights_check.json'), 'w'), indent=1)
