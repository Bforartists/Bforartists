import sys, os, json, math
sys.path.insert(0, r"D:\bfa_spikes_work\7175-settings\code")
import lab, numpy as np
from lab import ang
out = {}
for name in lab.SKELS:
    S = lab.load(name, mode="rest69")
    out[name] = {}
    for label, kw in (("two point pins (3000/30)", dict(scheme="soft", w_pin=3000.0, w_drag=30.0)), ("+ foot orientation pin w=3000", dict(scheme="soft", w_pin=3000.0, w_drag=30.0, orient_w=3000.0)), ("+ foot orientation pin w=30000", dict(scheme="soft", w_pin=3000.0, w_drag=30.0, orient_w=30000.0))):
        rec = {}
        for d in ("D1", "D3", "D5"):
            r, poses, tg = lab.run_case(S, d, kw)
            roll = max(np.degrees(ang(np.eye(3), p.W[S.idx["foot_" + s]])) for p in poses for s in "LR")
            hroll = max(np.degrees(ang(np.eye(3), p.W[S.idx["hand_" + s]])) for p in poses for s in "LR")
            r["foot_rotation_deg_max"] = float(roll); r["hand_rotation_deg_max"] = float(hroll); rec[d] = r
        out[name][label] = rec
        print(name, "|", label, "|", " ".join("%s foot rot %.1f hand rot %.1f deg drag %.2f foot pos slip %.2f it %.1f" % (d, rec[d]["foot_rotation_deg_max"], rec[d]["hand_rotation_deg_max"], rec[d]["drag_err_mm"]["mean"], rec[d]["foot_slip_mm"]["max"], rec[d]["iters"]["mean"]) for d in ("D1", "D3", "D5")), flush=True)
json.dump(out, open(r"D:\bfa_spikes_work\7175-settings\results\lab_orient2.json", "w"), indent=1)
