import sys, json, numpy as np
sys.path.insert(0,'code'); sys.path.insert(0,'code/p2')
import lab
from solver2 import M2DLS2
from solver_as import M2DLS2AS
out = {}
names = sys.argv[1].split(",")
for name in names:
    for d in ("D3s", "D3"):
        for orient in (None, 3000.0):
            for label, cls in (("DLS (agent)", M2DLS2), ("DLS + active set", M2DLS2AS)):
                S = lab.load(name, mode="anat_ankle", ankle_dorsi=45.0)
                kw = dict(scheme="soft", w_pin=3000.0, w_drag=30.0, orient_w=orient)
                r, poses, tg = lab.run_case(S, d, kw, solver_cls=cls)
                out.setdefault(name, {})["%s %s orient=%s" % (d, label, orient)] = r
                print("%-22s %-4s orient=%-6s %-18s drag miss mean %6.1f max %6.1f | foot slip %.2f | ankle-at-limit steps %d | jump %.1f | it %.1f" % (name, d, orient, label, r["drag_err_mm"]["mean"], r["drag_err_mm"]["max"], r["foot_slip_mm"]["max"], r["ankle_at_limit_steps"], r["joint_step_deg"]["max"], r["iters"]["mean"]), flush=True)
json.dump(out, open("out/as_%s.json" % names[0][:6].replace(" ", "_"), "w"), indent=1)
