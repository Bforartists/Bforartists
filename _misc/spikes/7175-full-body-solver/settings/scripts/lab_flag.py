import sys, os, json, math
sys.path.insert(0, r"D:\bfa_spikes_work\7175-settings\code")
import lab, numpy as np
out = {}
for name in lab.SKELS:
    S = lab.load(name, mode="rest69")
    r, poses, tg = lab.run_case(S, "D5", dict(scheme="soft", w_pin=3000.0, w_drag=30.0))
    pins, dj, tgs, info = lab.make_drag_gen2(S, "D5")
    err = np.array([np.linalg.norm(p.P[dj] - tgs[k]) for k, p in enumerate(poses)]) * 1e3
    flags = {}
    for tag, thr in (("ratio>=0.98", None), ("ratio>=0.995 & elbow at extension limit", 1)):
        f = []
        for p in poses:
            ok = False
            for e, el in (("hand_L", "farm_L"), ("hand_R", "farm_R")):
                ratio = p.info["reach"].get(e, 0.0)
                j = S.idx[el]; flex = S.flex_sign[j] * (p.rv[j] @ S.hinge_axis_loc[j]) + S.bend0[j]
                if thr is None: ok |= ratio >= 0.98
                else: ok |= (ratio >= 0.995 and flex <= math.radians(2.0))
            f.append(ok)
        f = np.array(f); bad = err > 5.0
        flags[tag] = dict(steps_flagged=int(f.sum()), steps_drag_over_5mm=int(bad.sum()), flagged_and_over=int((f & bad).sum()), over_but_not_flagged=int((~f & bad).sum()), flagged_but_fine=int((f & ~bad).sum()))
    out[name] = flags
    print(name, json.dumps(flags), flush=True)
json.dump(out, open(r"D:\bfa_spikes_work\7175-settings\results\lab_flag.json", "w"), indent=1)
