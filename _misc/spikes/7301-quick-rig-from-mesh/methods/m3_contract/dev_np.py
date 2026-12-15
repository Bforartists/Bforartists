"""dev_np.py - development harness: runs skeletonize_arrays on the mesh dump with system Python (no bpy).
Usage: python dev_np.py name [key=value ...]"""
import sys, os, json, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import skeletonize as sk
M = os.path.join(HERE, '..', '..', 'meshes')
name = sys.argv[1]; params = {}
for a in sys.argv[2:]:
    k, v = a.split('='); params[k] = float(v) if ('.' in v or 'e' in v) else int(v)
d = np.load(os.path.join(M, 'dump', name + '.npz'))
V = d['V'].astype(float); F = d['F'].astype(np.int64)
import skeletonize
n=len(V)
lo,hi=V.min(0),V.max(0); diag=np.linalg.norm(hi-lo)
Vw,Fw,_=sk._weld(V,F,1e-6*diag); Vn=(Vw-(lo+hi)/2)/diag
p=dict(sk.DEFAULTS); p.update(params); log=[]
t=time.time(); X,steps,cg=sk.contract(Vn,Fw,p,log); print('contract',time.time()-t,steps,cg)
for l in log: print(l)
