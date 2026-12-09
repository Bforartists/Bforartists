import sys; sys.path.insert(0,'.')
import harness as H, numpy as np, math
tag,k="devF","rigify"
d,arr=H.load(tag,k); m=d['meta']
D=m['deform']; names=[x['name'] for x in D]; par=[x['parent'] for x in D]
b=names.index("DEF-shoulder.L"); print("bone",b,"parent",names[par[b]] if par[b]>=0 else None)
for ri,r in enumerate(m['responses']):
    if r['ctrl'] in ("shoulder.L",) and r['kind']=='rot':
        rot=arr['rot'][ri].astype(float); dp=arr['dpos'][ri].astype(float); p=par[b]
        rr=rot[b]-rot[p]; print(r['ctrl'],r['axis'],r['state'],"abs ang %.3f"%np.linalg.norm(rot[b]),"par ang %.3f"%np.linalg.norm(rot[p]),"rel ang %.3f"%np.linalg.norm(rr), "dp %.4f"%np.linalg.norm(dp[b]), "dp_par %.4f"%np.linalg.norm(dp[p]))
