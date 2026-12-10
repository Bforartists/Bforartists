"""REVIEW v6: table of trunk_rv.py results"""
import json, glob, os, sys
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/review/kit/out/trunk")
rigs = ["plain", "rigify", "arp", "mixamo", "cloudrig"]; kits = ["v53", "v6", "patch", "v6bow"]
def g(r, k): return r.get(k, "-")
cases = sys.argv[1].split(",") if len(sys.argv) > 1 else None
allrows = {}
for rg in rigs:
    for k in kits:
        f = "%s/%s_%s.json" % (RV, rg, k)
        if os.path.exists(f): allrows[(rg, k)] = json.load(open(f))["rows"]
names = sorted(set(n for v in allrows.values() for n in v), key=lambda s: (s[0], int(''.join(c for c in s.split('_')[0][1:] if c.isdigit()) or 0)))
for n in names:
    if cases and not any(n.startswith(c) for c in cases): continue
    print("###", n); print("| rig | kit | miss | Spine2 / head / hands moved mm | largest sample mm (joint) | twist share deg | fwd bend share | side bend share | extra |"); print("|---|---|---|---|---|---|---|---|---|")
    for (rg, k), rows in allrows.items():
        r = rows.get(n)
        if r is None: continue
        if "error" in r: print("| %s | %s | error %s |" % (rg, k, r["error"][:80])); continue
        if "mesh_moved_mm" in r and "miss_mm" not in r: print("| %s | %s | touch mesh %s mm, keys %s |" % (rg, k, r["mesh_moved_mm"], r.get("keys"))); continue
        sh = lambda d: "/".join("%.1f" % v for v in d.values())
        ex = {kk: r[kk] for kk in r if kk in ("forearm_roll_deg", "upperarm_roll_deg", "hinge_offaxis_deg", "hinge_angle_change_deg", "knee_interior_deg_before_after", "elbow_interior_deg_before_after", "pin_slip_mm", "Hips_moved_mm")}
        print("| %s | %s | %s | %s / %s / %s, %s | %s (%s) | %s | %s | %s | %s |" % (rg, k, r["miss_mm"], g(r, "Spine2_moved_mm"), g(r, "HeadTop_moved_mm"), g(r, "RightHandTip_moved_mm"), g(r, "LeftHandTip_moved_mm"), r["largest_sample_move_mm"], r["largest_joint"], sh(r["twist_share"]), sh(r["bend_fwd_share"]), sh(r["bend_side_share"]), ex))
