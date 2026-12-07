import sys; sys.path.insert(0,'.')
import harness as H
out = H.run("mine_base", list_cap=999, order="ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio")
H.show(out,"V0 frozen order (my base)")
import pickle
