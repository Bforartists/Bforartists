import sys
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/tests/v57"))
import numpy as np, bpy
import v57h as H
from r5 import G
import r5
H.init("plain", "x")
C, R, S, J = G["C"], G["R"], G["S"], G["J"]
sk = C.skin; sk.refresh(force=True); it = sk.items[0]
print("verts", len(it["world"]), "W shape", it["Wj"].shape, "row sums", it["Wj"].sum(1)[:5])
dom = it["Wj"].argmax(1); 
for j in range(S.N): print(j, S.names[j], int((dom==j).sum()), round(float(it["Wj"][:,j].max()),2))
vd = H.view_dir(); print("vd", vd, "fwd", R.fwd, "up", R.up)
ch = S.idx[J["chest"]]; m = it["Wj"][:, ch] > 0.8; X = it["world"][m]; N = it["nrm"][m]
print("chest verts", m.sum(), X.mean(0) if m.any() else None, (N @ (-vd))[:10])
if m.any():
  p = X[0] + N[0]*0.003; print(H.pick_at(p, vd))
