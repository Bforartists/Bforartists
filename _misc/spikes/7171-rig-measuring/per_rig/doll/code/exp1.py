import exp
O = {
 "V0 frozen": exp.V0,
 "V1 shape first": exp.V1,
 "A: ik,carry,pivot,dof,mixed,shape,nmoved": "ik,carry,pivot,dof,mixed,shape,nmoved,nall,depth,state,pivotv,ratio",
 "B: ik,carry,pivot,mixed,shape,dof,nmoved": "ik,carry,pivot,mixed,shape,dof,nmoved,nall,depth,state,pivotv,ratio",
 "C: carry,pivot,mixed,shape,ik,nmoved": "carry,pivot,mixed,shape,ik,nmoved,nall,dof,depth,state,pivotv,ratio",
 "D: pivot,mixed,shape,ik,carry,nmoved": "pivot,mixed,shape,ik,carry,nmoved,nall,dof,depth,state,pivotv,ratio",
 "E: ik,carry,pivot,mixed,dof,shape,nmoved": "ik,carry,pivot,mixed,dof,shape,nmoved,nall,depth,state,pivotv,ratio",
 "F: ik,pivot,mixed,shape,carry,nmoved": "ik,pivot,mixed,shape,carry,nmoved,nall,dof,depth,state,pivotv,ratio",
}
for n,o in O.items(): exp.table(n, exp.run(exp.order_rank(o)))
