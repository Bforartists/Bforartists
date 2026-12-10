import json, sys, os
D = sys.argv[1]; labs = sys.argv[2].split(","); rigs = sys.argv[3].split(",") if len(sys.argv) > 3 else ["plain", "rigify", "arp", "mixamo", "cloudrig", "rigcreator"]
for rig in rigs:
    for lab in labs:
        try: d = json.load(open(os.path.join(D, "%s_%s.json" % (rig, lab))))["rows"]
        except Exception: print(rig, lab, "missing"); continue
        out = []
        for k in ["W1", "W2", "W3_bow", "SH_shoulder_back120", "TW_chest_front_+40", "HD_nose_+40"]:
            r = d.get(k)
            if not r: continue
            bd = {kk.split(":")[-1].lower(): v for kk, v in r.get("bends_deg", {}).items()}
            if k in ("W1", "W2"): out.append("%s reach %.0f miss %.0f head %.0f bends %s" % (k, r["chest_reach_mm"], r["miss_mm"], r["head_moved_mm"], [v for kk, v in bd.items() if kk.startswith("spine")] + [bd.get("neck")]))
            elif k == "W3_bow": out.append("bow miss %.0f spine %s neck %.0f hips %.0f" % (r["head_miss_mm"], [v for kk, v in bd.items() if kk.startswith("spine")], bd.get("neck", 0), r["hips_moved_mm"]))
            elif k.startswith("SH"): out.append("SH chest-tw %.1f handL %.0f" % (r["chest_twist_total_deg"], r["hand_L_moved_mm"]))
            else: out.append("%s tw %.1f/%d dArm %s hand %.0f" % (k[:2], r["reached_twist_deg"], r["target_deg"], r["arm_local_change_deg"][0], r.get("hand_moved_mm", 0)))
        print("%-10s %-5s | %s" % (rig, lab, " | ".join(out)))
