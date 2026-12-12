import sys, os
sys.path.insert(0, os.environ["NS_SCRIPTS"]); sys.path.insert(0, os.environ["PUPPET_TESTS"])
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = A[1]
import numpy as np, bpy, rv, scn61
G = scn61.open_scene({"plain": "blind_plain", "rigify": "blind_rigify", "tentacle": "tentacle", "steps": "steps"}[KIND], OUT)
S = G["S"]; print("NAMES", S.names, "N", S.N, "ndof", S.total_dof)
sv = G["R"].map.get("solver", {}); print("SOLVERCFG", {k: v for k, v in sv.items() if k != "stages"})
E = G["E"]; print("CONTACTS", [(c["jn"], c["a"], c["b"], c["e"]) for c in E.holding()])
sc = rv.sc(); print("FRAMES", sc.frame_start, sc.frame_end)
import puppet_window as PW
print("SOLVER", type(G["C"].solver), "BUDGET", G["C"].budget_ms)
