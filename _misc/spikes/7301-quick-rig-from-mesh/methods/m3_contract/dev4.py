import sys, os, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import skeletonize as sk
M = os.path.join(HERE, '..', '..', 'meshes')
name=sys.argv[1]
d=np.load(os.path.join(M,'dump',name+'.npz')); V=d['V'].astype(float); F=d['F'].astype(np.int64)
lo,hi=V.min(0),V.max(0); diag=np.linalg.norm(hi-lo); Vw,Fw,_=sk._weld(V,F,1e-6*diag); Vn=(Vw-(lo+hi)/2)/diag
# components of the input mesh
adj=[set() for _ in range(len(Vn))]
for a,b,c in Fw:
    adj[a].update((b,c)); adj[b].update((a,c)); adj[c].update((a,b))
comp,nc=sk._components(adj); print('mesh components',nc, np.bincount(comp)[:10])
p=dict(sk.DEFAULTS)
X,steps,cg=sk.contract(Vn,Fw,p)
C=sk._Collapser(X,Fw); C.run_faces()
al=[i for i in range(len(Vn)) if C.alive[i]]
comp,nc=sk._components(C.adj); print('after faces: alive',len(al),'components among alive', len(set(comp[al])))
