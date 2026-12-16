"""radius_check.py - found radius / truth radius at the nearest truth node, per mesh (median, 10th and 90th percentile,
share within 25 %).  System Python.  Usage: python radius_check.py [folder]"""
import json, sys, os, numpy as np
H=os.path.dirname(os.path.abspath(__file__)); T=os.path.join(H,'..','..','meshes','out')
d=os.path.join(H, sys.argv[1] if len(sys.argv)>1 else 'out'); res={}
for n in ['tentacle','snake_coiled','tail_fluffy','hose_loop','tree_bare','octopus','cactus','teddy_biped','duck_rubber','balloon_dog','tentacle_open']:
    t=json.load(open(os.path.join(T,n+'.skel.json'))); f=json.load(open(os.path.join(d,n+'.skel.json')))
    skip=set(t.get('skip_radius_check',[]))
    tn=np.array(t['nodes']); fn=np.array(f['nodes'])
    keep=[i for i in range(len(tn)) if i not in skip]
    r=[]
    for p in fn:
        dd=np.linalg.norm(tn[keep,:3]-p[:3],axis=1); j=keep[int(dd.argmin())]
        if dd.min()<tn[j,3]: r.append(p[3]/tn[j,3])
    r=np.array(r)
    res[n]=(len(r),float(np.median(r)),float(np.percentile(r,10)),float(np.percentile(r,90)),float((abs(r-1)<=0.25).mean()))
    print('%-14s n=%4d median %.2f p10 %.2f p90 %.2f within25%% %.2f'%((n,)+res[n]))
