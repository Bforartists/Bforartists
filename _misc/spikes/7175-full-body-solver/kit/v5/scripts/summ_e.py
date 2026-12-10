import json, numpy as np
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5/results/")
KINDS = ["none", "PIN_loc", "PIN_rot", "PIN_both", "LOCK_rot", "LOCK_stop", "LOCK_both"]
out = {}
for kind in ("plain", "rigify"):
    d = json.load(open(W + "s2_%s/joints/s2_%s_E.json" % (kind, kind)))["results"]; R_ = d["E"]; o = out[kind] = {}
    for cn in sorted(set(r["case"] for r in R_)):
        for sol in ("old", "puppet"):
            rr = [r for r in R_ if r["case"] == cn and r["solver"] == sol]
            P = {(r["kind"], r["label"]): np.array(r["joint_P1_mm"]) for r in rr}
            labs = sorted(set(r["label"] for r in rr))
            def diff(k1, k2): return float(max(np.abs(P[(k1, l)] - P[(k2, l)]).max() for l in labs))
            rows = {}
            for k in KINDS:
                rk = [r for r in rr if r["kind"] == k]
                rows[k] = dict(vs_none_mm=diff(k, "none"), vs_PIN_rot_mm=diff(k, "PIN_rot"), miss_worst=max(r["miss_rig_mm"] for r in rk), free_worst=max(r["free_move_max_mm"] for r in rk),
                               pin_worst=max(r["pin_rig_max_mm"] for r in rk), pin_rot_deg=max(r["pin_rot_rig_max_deg"] for r in rk), head=max(r["head_mm"] for r in rk), body=max(r["body_move_mm"] for r in rk))
            o["%s|%s" % (cn, sol)] = rows
    o["along"] = d.get("E_along")
json.dump(out, open(W + "SUMMARY_E.json", "w"), indent=1)
for kind in out:
    print("==", kind)
    for key, rows in out[kind].items():
        if key == "along": print("along", rows); continue
        print("%-10s" % key, " | ".join("%s %.0f/%.0f" % (k[:9], v["vs_none_mm"], v["vs_PIN_rot_mm"]) for k, v in rows.items()))
