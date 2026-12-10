import json, sys
fs = sys.argv[1:]
keys = ["miss_mm", "gap_max_mm", "readback_mm", "next_press_vs_solver_mm", "chest_twist_solver_deg", "chest_twist_read_deg", "slip_max_mm", "jump_max_mm", "rounds_mean"]
D = {f: json.load(open(f)) for f in fs}
scs = list(D[fs[0]]["scen"].keys())
for sc in scs:
    print("==", sc, "start readback", {f.replace(".json", "").replace("d_", ""): D[f]["scen"][sc]["start_readback_mm"] for f in fs if sc in D[f]["scen"]})
    n = len(D[fs[0]]["scen"][sc]["rows"])
    for i in range(n):
        print("  drag", i, D[fs[0]]["scen"][sc]["rows"][i]["drag"])
        for f in fs:
            r = D[f]["scen"][sc]["rows"][i]
            uf = r.get("unfollowed") or []
            print("    %-16s miss %6.1f gap %6.1f readback %6.1f nextpress %6.1f twist s/r %6.1f/%6.1f slip %5.2f jump %5.1f rounds %.2f unf %s" % (f.replace(".json", "").replace("d_", ""), r["miss_mm"], r["gap_max_mm"], r["readback_mm"], r["next_press_vs_solver_mm"], r["chest_twist_solver_deg"], r["chest_twist_read_deg"], r["slip_max_mm"], r["jump_max_mm"], r["rounds_mean"], [(u["joint"], u["mm"]) for u in uf][:2]))
