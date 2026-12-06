import sys, os, json
sys.path.insert(0, r"D:\bfa_spikes_work\7175-settings\code")
import lab
out = {}
for name in lab.SKELS:
    S = lab.load(name)
    out[name] = dict(rest_reach=lab.rest_reach(S), rules=list(S.rules))
    for d in ("D1", "D3", "D5"):
        r, _, _ = lab.run_case(S, d)
        out[name][d] = r
        print(name, d, "drag mean %.1f max %.1f | foot %.2f | hand %s | ankle hit %d | it %.1f" % (r["drag_err_mm"]["mean"], r["drag_err_mm"]["max"], r["foot_slip_mm"]["max"], r.get("hand_slip_mm", {}).get("max"), r["ankle_at_limit_steps"], r["iters"]["mean"]), flush=True)
json.dump(out, open(r"D:\bfa_spikes_work\7175-settings\results\lab_baseline_check.json", "w"), indent=1)
