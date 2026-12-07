import sys; sys.path.insert(0,'.')
import orders as O
REST="dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio"
cands = {
 "V0 frozen": "ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio",
 "V1 shape first": "shape,ik,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio",
 "A1 anc,V0": "anc,ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio",
 "A2 anc,ik,carry2,pivot,rest(V0)": "anc,ik,carry2,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio",
 "A3 ik,anc,carry2,pivot,rest": "ik,anc,carry2,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio",
 "A4 anc,shape,ik,carry,pivot,..": "anc,shape,ik,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio",
 "A5 anc,ik,carry2,pivot,shape,rest": "anc,ik,carry2,pivot,shape,dof,mixed,nmoved,nall,depth,state,pivotv,ratio",
 "A6 anc,carry2,shape,..": "anc,carry2,shape,ik,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio",
 "M4 ik,carry2,pivot,shape,nout0": "ik,carry2,pivot,shape,nout0,dof,mixed,nmoved,nall,depth,state,pivotv,ratio",
}
if __name__=="__main__":
    for v in ("base","bothw"):
        t=O.load(v); print("#### table",v, O.RIGN)
        for n,o in cands.items():
            r=O.score(t,o.split(",")); print("  %-40s"%n, [r[k] for k in O.RIGN], O.tot(r), "held", O.tot(r,O.RIGN[3:]))
