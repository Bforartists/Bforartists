import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/tests/p60")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/scenes"))
import h60, numpy as np, json
import tentacle_wall as TW, puppet_v60 as V60
M=sys.argv[sys.argv.index("--")+2]; G=h60.init("tube", sys.argv[sys.argv.index("--")+1]); V60.set_force(M)
TW.POSES=[(f,rx,(None if f==40 else d)) for f,rx,d in TW.POSES]; TW.build(G, method=M)
FR=list(range(1,61)); P=h60.eval_series(FR); st=lambda f: float(np.linalg.norm(P[f]-P[f-1],axis=1).max()*1e3)
print("STEPS", M, [(f, round(st(f),1)) for f in (37,38,39,40,41,42)])
