import sys; sys.path.insert(0,'.')
import lab, numpy as np
import measure_v3 as M3
tag,key,joint=sys.argv[1:4]; order=sys.argv[4] if len(sys.argv)>4 else "shape,ik,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio"
d,arr=lab.get(tag,key); meta=d["meta"]
a=M3.analyse(meta,arr,order=order,list_cap=10**6)
t,body=lab.TR.load(key); tb,_=lab.S.map_truth_bone(meta,t[joint]["bone"])
f=a["fk"].get(tb); ci={c["name"]:c for c in meta["controls"]}
print(key,joint,tb,"truth ctrl",t[joint]["ctrl"],"nq",f["n_qualifying"] if f else None)
seen=set()
for q in (f["qualifying"] if f else [])[:int(sys.argv[5]) if len(sys.argv)>5 else 25]:
    if (q["ctrl"],q["state"]) in seen: continue
    seen.add((q["ctrl"],q["state"])); c=ci[q["ctrl"]]
    print("  %-22s st%-2d nm%-4d carry=%d piv=%.3f rat=%.2f def=%d shape=%d vis=%d hide=%d ncon=%d %s"%(q["ctrl"],q["state"],q["nmoved"],q["carries"],q["pivot"],q["ratio"],c["deform"],c["custom_shape"],c["visible_collections"],c["hide"],c["n_constraints"],"<-- TRUTH" if q["ctrl"]==t[joint]["ctrl"] else ""))
