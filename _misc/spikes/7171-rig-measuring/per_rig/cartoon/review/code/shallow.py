"""Reviewer: a shape-free, visibility-free tie-break: prefer the shallower bone (an animator control sits above its helper). Output results/shallow.txt"""
import rk
EX = lambda f, b, s: dict(shallow=f["depth"].get(s["ctrl"], 0))
out = []
for nm, o in (("V0", rk.V0), ("V0 shallow before nmoved", "ik,carry,pivot,dof,mixed,shallow,nmoved,nall,shape,depth,state,pivotv,ratio"),
              ("V0 shallow after carry", "ik,carry,shallow,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio"),
              ("RD shallow before shape", "ik,carry,pivot,mixed,shallow,shape,dof,nmoved,nall,depth,state,pivotv,ratio")):
    for sn, sc in (("shipped", dict(extra=EX)), ("no_shapes", dict(extra=EX, ci_override=lambda c, ci: dict(ci, custom_shape=False)))):
        r = [rk.score(k, o, scen=sc)[0] for k in rk.RIGS]
        out.append("%-28s %-10s %s %d" % (nm, sn, r, sum(r)))
print("\n".join(out)); open(rk.OUT + "shallow.txt", "w").write("\n".join(out) + "\n")
