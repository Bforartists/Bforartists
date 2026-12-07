import json, sys, numpy as np
sys.path.insert(0,'.')
import truth as TR
W='D:/bfa_spikes_work/7171-measure/per_rig/bodymech/results/'
def load(k):
    L=json.load(open(W+'live_%s.json'%k)); Z=np.load(W+'live_%s.npz'%k); E=json.load(open(W+'explore_%s.json'%k))
    chan=[tuple(c) for c in L['channels']]; dn=L['deform']; par={b['name']:b['parent'] for b in E['bones']}; dset=set(dn)
    dpar=[]
    for n in dn:
        p=par[n]
        while p is not None and p not in dset: p=par[p]
        dpar.append(dn.index(p) if p else -1)
    return L,Z,E,chan,dn,dpar
def subtree(dpar,i):
    out=[i]; ch=[j for j,p in enumerate(dpar) if p==i]
    for c in ch: out+=subtree(dpar,c)
    return out
def resp(k,ctrl,state,L,Z,chan):
    rot=Z['rot'+state]; dp=Z['dp'+state]; step=L['step']
    return {i:(rot[ci],dp[ci],int(Z['nall'+state][ci])) for ci,(n,i) in enumerate(chan) if n==ctrl}
def summarize(k,bone,ctrl,L,Z,chan,dn,dpar,thr=1e-3):
    j=dn.index(bone); sub=subtree(dpar,j); step=L['step']; out={}
    for st in ('S0','S1'):
        r=resp(k,ctrl,st,L,Z,chan)
        rows=[]
        for i,(rot,dp,nall) in sorted(r.items()):
            ang=np.linalg.norm(rot,axis=1); disp=np.linalg.norm(dp,axis=1)
            moved=(ang>thr)|(disp>thr*0.2)
            ratio=ang[j]/step; piv=np.linalg.norm(dp[j])/(2*np.sin(min(ang[j],3)/2)) if ang[j]>1e-6 else None
            kids=[x for x in sub if x!=j]
            carry=None
            if kids: carry=float((np.linalg.norm(rot[kids]-rot[j],axis=1)<0.25*step).mean())
            rows.append(dict(ch=i,ratio=round(float(ratio),3),pivot=None if piv is None else round(float(piv),3),nmoved=int(moved.sum()),carry=carry,nall=nall))
        out[st]=rows
    return out
if __name__=="__main__":
    k=sys.argv[1]; L,Z,E,chan,dn,dpar=load(k)
    d=json.load(open(W+'rep_%s.json'%k)); fk=d['analysis']['fk']
    tr,_=TR.load(k)
    for jn in sys.argv[2:]:
        t=tr[jn]; bone=t['bone']; mc=fk[bone]['best']['ctrl'] if fk[bone]['best'] else None
        print('==',jn,bone,'truth',t['ctrl'],'measured',mc)
        for lab,c in (('truth',t['ctrl']),('meas',mc)):
            if c is None: continue
            s=summarize(k,bone,c,L,Z,chan,dn,dpar)
            for st in ('S0','S1'): print('   %s %-18s %s'%(lab,c,st),[ (r['ch'],r['ratio'],r['pivot'],r['nmoved'],None if r['carry'] is None else round(r['carry'],2)) for r in s[st]])
