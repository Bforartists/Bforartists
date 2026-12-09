import sys; sys.path.insert(0,'.')
import orders as O, search as S
cands = {
 "V0 frozen": "ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio",
 "V1 shape first": "shape,ik,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio",
 "M1 ik,carry2,pivot,nout0,dof,mixed,nmoved,nall,shape": "ik,carry2,pivot,nout0,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio",
 "M2 ik,carry2,pivot,nout0,shape": "ik,carry2,pivot,nout0,shape,dof,mixed,nmoved,nall,depth,state,pivotv,ratio",
 "M3 ik,carry2,nout0,pivot,shape": "ik,carry2,nout0,pivot,shape,dof,mixed,nmoved,nall,depth,state,pivotv,ratio",
 "M4 ik,carry2,pivot,shape,nout0": "ik,carry2,pivot,shape,nout0,dof,mixed,nmoved,nall,depth,state,pivotv,ratio",
 "M5 ik,carry2,pivot,nout0,nmoved,shape": "ik,carry2,pivot,nout0,nmoved,shape,nall,dof,mixed,depth,state,pivotv,ratio",
 "M6 ik,carry2,pivot,dof,mixed,nout0,nmoved,nall,shape": "ik,carry2,pivot,dof,mixed,nout0,nmoved,nall,shape,depth,state,pivotv,ratio",
 "M7 ik,carry2,pivot,nout,nmoved,shape": "ik,carry2,pivot,nout,nmoved,shape,dof,mixed,nall,depth,state,pivotv,ratio",
}
for v in ("base","rel","relw"):
    print("#### table", v)
    for n, o in cands.items():
        r = S.evalorder(o.split(",")) if False else None
