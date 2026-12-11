import sys; sys.path.insert(0,(__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/tests/p59"))
import h59, numpy as np
G=h59.init("tube", (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/tests/out/probe3"))
S=G["S"]; R=G["R"]
P=h59.Pw(); print({n:np.round(P[i],3).tolist() for n,i in S.idx.items()})
print("controls", [it[0] for it in R.plan(G["C"].mode)])
print("K", R.K, "height", R.height_world, "lat", R.lat, "up", R.up, "fwd", R.fwd)
