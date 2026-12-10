import json, sys
s = sys.argv[1]; pins = sys.argv[2] if len(sys.argv) > 2 else "root loc"; tg = sys.argv[3] if len(sys.argv) > 3 else "a"
d = json.load(open((__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/results/bend_%s_%s.json") % (s, tg)))
print("== %s tip=%s pins=%s" % (s, d["tip"], pins))
print("variant                       target      miss  slip  total maxSh  cv  slope baseThird tipThird pops | bend per joint")
for r in d["rows"]:
    if r.get("error"): print(r["variant"], r["error"]); continue
    if r["pins"] != pins: continue
    print("%-29s %2.2f@%-3d %6.1f %5.2f %6.1f %.2f %.2f %5.2f  %.2f %.2f  %d | %s" % (r["variant"], r["target"]["r"], r["target"]["deg"], r["miss_mm"], r["slip_mm"], r["total"], r["max_share"], r["cv"], r["slope_deg_per_joint"], r["base_third_share"], r["tip_third_share"], r["pops"], " ".join("%.0f" % x for x in r["bend_chain"])))
