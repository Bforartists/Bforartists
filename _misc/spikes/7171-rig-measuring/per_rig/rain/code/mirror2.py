import numpy as np
def depth_of(ab, n):
    d=0; p=ab[n]["parent"]
    while p: d+=1; p=ab[p]["parent"]
    return d
def mirror(meta, arr, resp_moved, tiebreak=True, states=(0,1), near_axis_ok=False):
    """pairs of controls with mirrored response sets. tiebreak: among partners with the same mirrored response set and the same distance, prefer the one that has the same structural signature (deform flag, custom shape, rotation mode, locks, parent depth, number of constraints)"""
    D=meta["deform"]; nd=len(D); Hh=np.array([d["head"] for d in D]); x0=float((Hh[:,0].max()+Hh[:,0].min())/2); tol=0.02*meta["height"]
    mir=np.full(nd,-1)
    for i in range(nd):
        p=Hh[i].copy(); p[0]=2*x0-p[0]; dd=np.linalg.norm(Hh-p,axis=1); j=int(dd.argmin())
        if dd[j]<tol and (j!=i or abs(Hh[i,0]-x0)<tol): mir[i]=j
    ctrls={c["name"]:c for c in meta["controls"]}; ab={b["name"]:b for b in meta["all_bones"]}
    sets={}
    for ri,r in enumerate(meta["responses"]):
        if r["state"] not in states: continue
        mv=resp_moved[ri]
        if mv.any(): sets[r["ctrl"]]=sets.get(r["ctrl"],np.zeros(nd,bool))|mv
    def sig(n):
        c=ctrls[n]; return (bool(c["deform"]),bool(c["custom_shape"]),c["rotation_mode"],tuple(c["lock_rot"]),tuple(c["lock_loc"]),depth_of(ab,n),c["n_constraints"],bool(c["connected"]))
    pairs=[]; used=set()
    names_c=sorted(sets,key=lambda n:ctrls[n]["head"][0])
    for a in names_c:
        if a in used: continue
        ha=np.array(ctrls[a]["head"]); pa=ha.copy(); pa[0]=2*x0-pa[0]
        if abs(ha[0]-x0)<tol and not near_axis_ok: continue
        sa=sets[a]; mapped=np.zeros(nd,bool)
        for i in np.where(sa)[0]:
            if mir[i]>=0: mapped[mir[i]]=True
        best=None
        for b in sets:
            if b==a or b in used: continue
            hb=np.array(ctrls[b]["head"]); dist=float(np.linalg.norm(hb-pa))
            if dist>tol*2: continue
            if near_axis_ok and abs(hb[0]-ha[0])<0.25*tol: continue    # a control on the plane may not pair with something on the same side (twin at the same place)
            sb=sets[b]; u=(mapped|sb).sum(); j=(mapped&sb).sum()/u if u else 0
            if j<0.8: continue
            mism=sum(1 for x,y in zip(sig(a),sig(b)) if x!=y) if tiebreak else 0
            key=(round(dist,4),mism,-j) if tiebreak else (dist,)
            if best is None or key<best[0]: best=(key,b)
        if best: used|={a,best[1]}; pairs.append((a,best[1]))
    return pairs
