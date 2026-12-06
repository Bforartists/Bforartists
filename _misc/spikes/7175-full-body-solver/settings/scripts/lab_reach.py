import sys, os, json, math
sys.path.insert(0, r"D:\bfa_spikes_work\7175-settings\code")
import lab, numpy as np
part = int(sys.argv[sys.argv.index("--") + 1]); nparts = int(sys.argv[sys.argv.index("--") + 2])
WEIGHTS = json.loads(sys.argv[sys.argv.index("--") + 3]) if len(sys.argv) > sys.argv.index("--") + 3 else {}
base = dict(scheme="soft"); base.update(WEIGHTS)
def with_(**k): d = dict(base); d.update(k); return d
CFGS = [("baseline", with_(), None), ("margin 1%", with_(reach="margin", reach_margin=0.01), None), ("margin 3%", with_(reach="margin", reach_margin=0.03), None), ("margin 5%", with_(reach="margin", reach_margin=0.05), None),
        ("relax pin w x0.05 within 3% of full", with_(reach="relax", reach_margin=0.03, relax_factor=0.05), None), ("relax pin w x0.2 within 3%", with_(reach="relax", reach_margin=0.03, relax_factor=0.2), None),
        ("clavicle +-40 deg", with_(), 40.0), ("prio pins>drag", with_(scheme="prio"), None), ("prio + clavicle 40", with_(scheme="prio"), 40.0),
        ("oracle (prio, 100 it, clav 40)", dict(scheme="prio", max_iter=100, mu=1e-4, lam_min=1e-3), 40.0)]
out = {}
for name in [n for i, n in enumerate(lab.SKELS) if i % nparts == part]:
    out[name] = {}
    for label, kw, clav in CFGS:
        S = lab.load(name, mode="rest69")
        if clav:
            for s in "LR":
                j = S.idx["clav_" + s]; S.lo[j] = -math.radians(clav); S.hi[j] = math.radians(clav)
        rec = {}
        for d in ("D5", "D2"):
            r, poses, tg = lab.run_case(S, d, kw); rec[d] = r
            # steps in which any pinned hand chain was reported at >= 98 % of full reach (before any margin)
            rec[d]["steps_flagged_full_reach"] = int(sum(1 for p in poses if max(list(p.info["reach"].values()) or [0]) >= 0.98)) if d == "D5" else None
        out[name][label] = rec
        r = rec["D5"]
        print(name, "|", label, "| D5 drag %.1f/%.1f hand slip %.2f/%.2f foot %.2f it %.1f rej %.1f flagged %s | D2 drag max %.0f foot %.2f jump %.1f" % (r["drag_err_mm"]["mean"], r["drag_err_mm"]["max"], r["hand_slip_mm"]["mean"], r["hand_slip_mm"]["max"], r["foot_slip_mm"]["max"], r["iters"]["mean"], r["rejected_mean"], r["steps_flagged_full_reach"],
              rec["D2"]["drag_err_mm"]["max"], rec["D2"]["foot_slip_mm"]["max"], rec["D2"]["joint_step_deg"]["max"]), flush=True)
    json.dump(out, open(r"D:\bfa_spikes_work\7175-settings\results\lab_reach_%d.json" % part, "w"), indent=1)
