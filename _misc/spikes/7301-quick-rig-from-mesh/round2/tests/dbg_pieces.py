import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
import numpy as np
a = rv.args()
rv.use_code('r2')
from bfa_quick_rig import pipeline as PL, graph as G, pieces as PC
for n in a['names'].split(','):
    s, objs = rv.open_mesh(n)
    V, F = G.gather_world(objs)
    diag = float(np.linalg.norm(V.max(0) - V.min(0)))
    fl = G.face_shells(F, len(V))
    labels = [int(l) for l in np.unique(fl)]
    print('==', n, 'shells', len(labels), 'diag %.3f' % diag, 'closed', PC._closed_shells(F, fl, labels))
    for eps in (0.002, 0.005, 0.01, 0.02):
        t = G.touching_shells(V, F, fl, {l: eps * diag for l in labels})
        print('  eps', eps, 'touch', sorted(t) if t is not None else None, 'groups', [len(g) for g in PC._components(labels, t)] if t is not None else None)
    vl = -np.ones(len(V), int)
    for k in range(3):
        vl[F[:, k]] = fl
    from mathutils.kdtree import KDTree
    for i, la in enumerate(labels):
        for lb in labels[i + 1:]:
            A, B = V[vl == la], V[vl == lb]
            kd = KDTree(len(B))
            for k, p in enumerate(B): kd.insert(p.tolist(), k)
            kd.balance()
            d = min(kd.find(p.tolist())[2] for p in A[::max(1, len(A) // 800)])
            ta = np.sort(A.max(0) - A.min(0))[0]; tb = np.sort(B.max(0) - B.min(0))[0]
            print('   pair', la, lb, 'gap %.4f' % d, 'thin %.3f %.3f' % (ta, tb), 'gap/thin %.2f' % (d / min(ta, tb)))
