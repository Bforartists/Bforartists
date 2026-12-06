import sys, os, json, math
sys.path.insert(0, r"D:\bfa_spikes_work\7175-settings\code")
import lab, numpy as np
part = int(sys.argv[sys.argv.index("--") + 1]); nparts = int(sys.argv[sys.argv.index("--") + 2])
CFGS = [("w_pin=%g w_drag=%g" % (p, d), dict(scheme="soft", w_pin=p, w_drag=d)) for p, d in
        ((300, 3), (3000, 30), (30000, 300), (3000, 100), (30000, 1000), (3000, 300), (300, 30), (300, 10), (3e5, 3e3))]
out = {}
for name in [n for i, n in enumerate(lab.SKELS) if i % nparts == part]:
    out[name] = {}
    for label, kw in CFGS:
        S = lab.load(name, mode="rest69"); rec = {}
        for d in ("D1", "D3", "D5", "D2", "D4"):
            r, poses, tg = lab.run_case(S, d, kw); rec[d] = r
        out[name][label] = rec
        print(name, "|", label, "|", " ".join("%s drag %.2f/%.2f slipF %.2f%s it %.1f rej %.1f cap %.0f%% jmp %.1f" % (d, rec[d]["drag_err_mm"]["mean"], rec[d]["drag_err_mm"]["max"], rec[d]["foot_slip_mm"]["max"], (" slipH %.2f" % rec[d]["hand_slip_mm"]["max"]) if "hand_slip_mm" in rec[d] else "", rec[d]["iters"]["mean"], rec[d]["rejected_mean"], rec[d]["capped_pct"], rec[d]["joint_step_deg"]["max"]) for d in ("D1", "D3", "D5", "D2", "D4")), flush=True)
    json.dump(out, open(r"D:\bfa_spikes_work\7175-settings\results\lab_weights2_%d.json" % part, "w"), indent=1)
