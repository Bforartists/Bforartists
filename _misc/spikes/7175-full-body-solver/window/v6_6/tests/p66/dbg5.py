import sys, os
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_6/tests/p66"))
import numpy as np, bpy, oct as O, h60
A = sys.argv[sys.argv.index("--") + 1:]; G = O.setup(A[0]); C = G["C"]; E = G["E"]; R = G["R"]; J = "t09"; j = h60.jidx(J)
h60.at(1); h60.key_all(1); O.drag(J, np.array([0.0, 0.35, 0.10]), 20); O.sync(); h60.autokey(True)
print("TXT", O.op_toggle(J, 10)); print("TXT", O.op_toggle(J, 11)); O.sync()
cs = [c for c in E.read() if c["jn"] == J and c["kind"] == "loc"]; print("CS", [(c["a"], c["e"], c["b"]) for c in cs])
pl = E.plants[cs[0].key()]
for f in range(8, 21): print("D", f, round(float(np.linalg.norm(O.pose_at(f)[j] - R.to_world(pl["loc"])) * 1e3), 3))
# a 14-off case: the held joint at 13 before / after a repose on 14
O.op_toggle(J, 10) 
