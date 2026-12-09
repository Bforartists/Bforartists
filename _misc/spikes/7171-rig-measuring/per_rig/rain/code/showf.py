import sys; sys.path.insert(0,'.')
import lab, numpy as np
import measure_v3 as M3
tag,key,joint=sys.argv[1:4]; n=int(sys.argv[4]) if len(sys.argv)>4 else 14
d,arr=lab.get(tag,key); meta=d["meta"]
t,body=lab.TR.load(key); tb,_=lab.S.map_truth_bone(meta,t[joint]["bone"])
# monkeypatch: capture feats by running analyse with order 'ndef' then reading summ via closure is hard; recompute from fk qualifying + best
a=M3.analyse(meta,arr,order="shape,ik,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio",list_cap=10**6)
f=a["fk"][tb]
ab={x["name"]:x for x in meta["all_bones"]}
def depth(n):
    k=0;p=ab[n]["parent"]
    while p: k+=1;p=ab[p]["parent"]
    return k
print(key,joint,tb,"truth",t[joint]["ctrl"])
rows=[f["best"]]+f["runners_up"]
print("best/runners:",[(x["ctrl"],x["state"],x["nmoved"],x["n_all"],x["channels"],x["mixed"]) for x in rows])
