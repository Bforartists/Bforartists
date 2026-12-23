"""Summary of t1 results: worst per limb and direction, plain poses apart from the ones two-bone IK cannot hold. Plain Python."""
import json, sys
HARD = ("locked_straight", "twist_fore", "hyper")
for f in sys.argv[1:]:
    d = json.load(open(f)); print("##", f.split("/")[-1][3:-5], "guess %.1fs" % d["seconds"], d["messages"])
    for l in d["limbs"]:
        if l["kind"].startswith("small"): continue
        n = l["side"] + " " + l["kind"]
        print("  ", n, l["status"], "chk", l.get("self_check_pct"), "IK", l.get("ik_control"), "FK", l.get("fk_controls"), l.get("pole_role"), l.get("pole_control"), l.get("switch_bone"), l.get("switch_prop"), l.get("ik_value"), "" if l["status"] == "guessed" else l["message"])
    keys = []
    for r in d["rows"]:
        k = (r["limb"], r["kind"], "hard" if r["pose"] in HARD else "normal")
        if k not in keys: keys.append(k)
    for k in keys:
        s = [r for r in d["rows"] if (r["limb"], r["kind"], "hard" if r["pose"] in HARD else "normal") == k]
        w = max(s, key=lambda r: r["bone_mm"])
        print("     ", *k, "bone %.3fmm %.2f%% (%s, %s) mesh %.2fmm deg %.1f said %.3f t %.2fs" % (w["bone_mm"], w["pct"], w["pose"], w["worst"], max(r["mesh_mm"] for r in s), max(r["deg"] for r in s), max(r["said_mm"] for r in s), max(r["sec"] for r in s)), "other:%s" % sorted({tuple(o) for r in s for o in r["other"]})[:4] if any(r["other"] for r in s) else "", "locsc:%s" % sorted({o for r in s for o in r["loc_scale"]}) if any(r["loc_scale"] for r in s) else "")
