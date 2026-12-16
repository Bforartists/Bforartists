import sys, os, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import skeletonize as sk
M = os.path.join(HERE, '..', '..', 'meshes')
name=sys.argv[1]; params={}
for a in sys.argv[2:]:
    k, v = a.split('='); params[k] = float(v) if ('.' in v or 'e' in v) else int(v)
d=np.load(os.path.join(M,'dump',name+'.npz')); V=d['V'].astype(float); F=d['F'].astype(np.int64)
lo,hi=V.min(0),V.max(0); diag=np.linalg.norm(hi-lo); Vw,Fw,_=sk._weld(V,F,1e-6*diag); Vn=(Vw-(lo+hi)/2)/diag
p=dict(sk.DEFAULTS); p.update(params)
X,steps,cg=sk.contract(Vn,Fw,p)
print('orig extent',Vn.max(0)-Vn.min(0)); print('contracted extent',X.max(0)-X.min(0))
# distance of contracted points to truth line
t=json.load(open(os.path.join(M,'out',name+'.skel.json'))); T=(np.array(t['nodes'])[:,:3]-(lo+hi)/2)/diag
dd=np.sqrt(((X[:,None,:]-T[None])**2).sum(2)).min(1)
print('contracted dist to nearest truth node: median %.4f max %.4f ; truth spacing ~'%(np.median(dd),dd.max()))
np.save(os.path.join(HERE,'tmp','X_%s.npy'%name),X)
