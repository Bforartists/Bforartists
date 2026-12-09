import json, numpy as np, sys
R='D:/bfa_spikes_work/7171-measure/results/'
def margins(k, tag='heldF'):
    d=json.load(open(R+'%s_%s.json'%(tag,k))); a=dict(np.load(R+'%s_%s_resp.npz'%(tag,k))); m=d['meta']
    D=m['deform']; names=[x['name'] for x in D]; dparent=[x['parent'] for x in D]
    eps_r,eps_t=m['eps_r'],m['eps_t']; out=[]
    for ri,r in enumerate(m['responses']):
        if r['kind']!='loc': continue
        rot=a['rot'][ri]; dp=a['dpos'][ri]; ang=np.linalg.norm(rot,axis=1); disp=np.linalg.norm(dp,axis=1)
        moved=(ang>eps_r)|(disp>eps_t)
        if not moved.any(): continue
        delta=r['step']*m['rig_scale']; ratio=disp/delta
        for e in np.where(moved)[0]:
            chain=[]; p=dparent[e]
            while p>=0 and ang[p]>eps_r*5 and len(chain)<6: chain.append(p); p=dparent[p]
            if len(chain)<2: continue
            root=chain[-1]
            if ratio[e]>=0.5 and ratio[root]<0.2:
                rv=rot[chain]; pa=np.linalg.svd(rv,full_matrices=False)[2][0]; proj=rv@pa
                mx=np.abs(proj).max(); pos=proj.max(); neg=proj.min()
                opp=min(abs(pos),abs(neg))/mx if pos>0>neg else 0.0   # opposition strength (fraction of the largest projection) of the weaker sign
                # frozen rule keeps channels only |proj|>0.2 max
                bigm=np.abs(proj)>0.2*mx; passed=bool(proj[bigm].max()>0>proj[bigm].min())
                out.append(dict(ctrl=r['ctrl'],state=r['state'],axis=r['axis'],end=names[e],nchain=len(chain),min_over_max=round(float(min(abs(proj.max()),abs(proj.min()))/mx),3),weaker_sign_over_max=round(float(min(abs(max(proj.max(),0)),abs(min(proj.min(),0)))/mx),3),passed=passed,end_ratio=round(float(ratio[e]),2),root_ratio=round(float(ratio[root]),2)))
    return out
if __name__=="__main__":
    for k in ('bm_jack','bm_jill'):
        print(k)
        seen=set()
        for x in margins(k):
            key=(x['ctrl'],x['axis'],x['end'],x['state'])
            if key in seen or x['state']!=0: continue
            seen.add(key); print('  ',x)
