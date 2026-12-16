import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K
import numpy as np
import bpy
from mathutils.bvhtree import BVHTree
from bfa_quick_rig import graph as G
a = K.parse_args()
n = a['mesh']; shape = a.get('shape', 'LIMBS')
s, objs = K.open_mesh(n)
V, F = G.gather_world(objs)
bvh = BVHTree.FromPolygons([tuple(v) for v in V.tolist()], [tuple(t) for t in F.tolist()])
nodes, edges, info = G.centre_line(objs, shape, 0.6)
g = G.load_graph(nodes, edges)
G.inside_radii(g, bvh)
comps = g.pieces()
print('pieces', len(comps), [len(c) for c in comps])
S = [G._samples(g, c) for c in comps]
for i in range(len(comps)):
    for j in range(i + 1, len(comps)):
        A, B = S[i][0], S[j][0]
        ra = np.array([m[3] for m in S[i][1]]); rb = np.array([m[3] for m in S[j][1]])
        D = np.linalg.norm(A[:, None] - B[None], axis=2)
        Gp = D - (ra[:, None] + rb[None])
        k = np.unravel_index(np.argmin(Gp), Gp.shape)
        print(i, j, 'dist %.4f gap %.4f ra %.4f rb %.4f thr %.4f' % (D[k], Gp[k], ra[k[0]], rb[k[1]], 0.5 * min(ra[k[0]], rb[k[1]])))
