import sys; sys.path.insert(0,'.')
import lab, importlib
import measure_v3 as M3
base="ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio"
V2="shape,ik,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio"
orders={
 "V0":base, "V2":V2,
 "ndef+V0":"ndef,"+base, "ndef+V2":"ndef,"+V2,
 "gate+V0":"gate,"+base, "ndef,gate+V2":"ndef,gate,"+V2,
 "V2 ndef after ik":"shape,ik,ndef,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio",
 "ndef,shape,V0rest":"ndef,shape,ik,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio",
 "ndef,ik,carry,pivot,dof,gate,nmoved...":"ndef,ik,carry,pivot,dof,gate,mixed,nmoved,nall,shape,depth,state,pivotv,ratio",
 "ndef,vis,V2":"ndef,vis,"+V2,
}
names=[k for t,k in lab.RIGS]
print("%-34s"%"order", " ".join("%7s"%n[:7] for n in names), " dev held")
for n,o in orders.items():
    r=lab.score_order(M3,o)
    a=[r[k]["A"] for k in names]
    print("%-34s"%n," ".join("%7d"%x for x in a), " %3d %3d"%(sum(a[:3]),sum(a[3:])), " body_ok:", "".join("1" if r[k]["body_ok"] else "0" for k in names))
