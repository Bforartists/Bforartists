import sys, numpy as np
sys.path.insert(0,'code'); sys.path.insert(0,'code/p2')
import lab
from solver2 import M2DLS2
from solver_as import M2DLS2AS
for name, d in (("Rain v2","D1"),("cartoon character","D5"),("Body Mechanics Jill","D5"),("MrBHead","D5")):
    for label, cls in (("DLS (agent)", M2DLS2), ("DLS + active set", M2DLS2AS)):
        S = lab.load(name, mode="anat_all", ankle_dorsi=45.0)
        r, poses, tg = lab.run_case(S, d, dict(scheme="soft", w_pin=3000.0, w_drag=30.0), solver_cls=cls)
        print("%-20s %s anat_all %-18s drag miss mean %.1f max %.1f jump %.1f" % (name, d, label, r["drag_err_mm"]["mean"], r["drag_err_mm"]["max"], r["joint_step_deg"]["max"]), flush=True)
