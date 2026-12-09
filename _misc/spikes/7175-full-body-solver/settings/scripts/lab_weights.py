import sys, os, json, math
sys.path.insert(0, r"D:\bfa_spikes_work\7175-settings\code")
import lab, numpy as np
part = int(sys.argv[sys.argv.index("--") + 1]); nparts = int(sys.argv[sys.argv.index("--") + 2])
CFGS = [("soft w_drag=%g" % w, dict(scheme="soft", w_drag=w)) for w in (1, 3, 10, 30, 100, 300, 1000, 3000)] + \
       [("soft w_pin=30 w_drag=300", dict(scheme="soft", w_pin=30.0, w_drag=300.0)), ("soft w_pin=3 w_drag=300 (drag first)", dict(scheme="soft", w_pin=3.0, w_drag=300.0)),
        ("prio pins>drag", dict(scheme="prio", w_drag=3.0)),
        ("oracle (prio, 100 iter, mu 1e-4, lam 1e-3)", dict(scheme="prio", max_iter=100, mu=1e-4, lam_min=1e-3))]
out = {}
names = [n for i, n in enumerate(lab.SKELS) if i % nparts == part]
for name in names:
    out[name] = {}
    for label, kw in CFGS:
        S = lab.load(name, mode="rest90" if label.startswith("oracle") else "rest69")
        rec = {}
        for d in ("D1", "D3", "D5"):
            r, poses, tg = lab.run_case(S, d, kw); rec[d] = r
        out[name][label] = rec
        print(name, "|", label, "|", " ".join("%s drag %.2f/%.2f slipF %.2f%s it %.1f rej %.1f cap %.0f%% jmp %.1f" % (d, rec[d]["drag_err_mm"]["mean"], rec[d]["drag_err_mm"]["max"], rec[d]["foot_slip_mm"]["max"], (" slipH %.2f" % rec[d]["hand_slip_mm"]["max"]) if "hand_slip_mm" in rec[d] else "", rec[d]["iters"]["mean"], rec[d]["rejected_mean"], rec[d]["capped_pct"], rec[d]["joint_step_deg"]["max"]) for d in ("D1", "D3", "D5")), flush=True)
    json.dump(out, open(r"D:\bfa_spikes_work\7175-settings\results\lab_weights_%d.json" % part, "w"), indent=1)
