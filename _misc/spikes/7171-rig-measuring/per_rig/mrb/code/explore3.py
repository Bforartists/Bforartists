import sys; sys.path.insert(0,'.')
import harness as H
V0="ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio"
for rel in (False, True):
    out = H.run("mine_base", list_cap=999, order=V0, rel=rel)
    H.show(out,"V0 rel=%s"%rel)
    print("   in-qualifying:", {k:v[1] for k,v in out.items()}, sum(v[1] for v in out.values()))
