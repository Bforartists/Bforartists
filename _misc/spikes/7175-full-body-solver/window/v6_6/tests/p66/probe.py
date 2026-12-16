import sys, os
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_6/tests/p60"))
import h60, numpy as np
A = sys.argv[sys.argv.index("--") + 1:]; G = h60.init("tube", A[0]); S = G["S"]
print("NAMES", list(S.names)); print("PARENT", list(S.parent)); print("PLAN", [it[:3] for it in G["R"].plan(G["C"].mode)])
print("P", np.round(h60.Pw(), 3).tolist())
print("endpts", [S.names[j] for j in range(S.N) if S.is_end[j]])
