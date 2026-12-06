import sys, json, numpy as np
sys.path.insert(0,'code'); sys.path.insert(0,'code/p2')
import lab
from solver_prio2 import M2Prio2
from solver2 import M2DLS2
out = {}
for name in lab.SKELS:
    for label, cls, kw in (("soft 3000/30", M2DLS2, dict(scheme="soft", w_pin=3000.0, w_drag=30.0)), ("prio (agent)", M2DLS2, dict(scheme="prio", w_pin=300.0, w_drag=3.0)), ("prio2 (review)", M2Prio2, dict(w_pin=300.0, w_drag=3.0))):
        rec = {}
        for d in ("D1", "D3", "D5", "D2"):
            S = lab.load(name, mode="rest69"); r, _, _ = lab.run_case(S, d, kw, solver_cls=cls); rec[d] = r
        out.setdefault(name, {})[label] = rec
        print(name, "|", label, "|", " ".join("%s drag %.2f foot %.2f%s jmp %.1f it %.1f" % (d, rec[d]["drag_err_mm"]["mean"], rec[d]["foot_slip_mm"]["max"], (" hand %.2f" % rec[d]["hand_slip_mm"]["max"]) if "hand_slip_mm" in rec[d] else "", rec[d]["joint_step_deg"]["max"], rec[d]["iters"]["mean"]) for d in rec), flush=True)
json.dump(out, open("out/prio2.json", "w"), indent=1)
