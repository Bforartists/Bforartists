import json, sys, numpy as np
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5/results/")
tag = sys.argv[1] if len(sys.argv) > 1 else "main"
out = {}
for kind in ("plain", "rigify"):
    res = {}
    for su in ("S", "N"):
        res.update(json.load(open(W + "s2_%s/%s/s2_%s_%s.json" % (kind, tag, kind, su)))["results"])
    o = out[kind] = {}
    for sn, rows in res.items():
        o[sn] = {}
        for sol in ("old", "puppet"):
            r = [x for x in rows if x["solver"] == sol]
            if not r: continue
            o[sn][sol] = dict(n=len(r), miss_worst=max(x["miss_rig_mm"] for x in r), miss_median=float(np.median([x["miss_rig_mm"] for x in r])), pin_worst=max(x["pin_rig_max_mm"] for x in r),
                              pin_rot_worst_deg=max(x["pin_rot_rig_max_deg"] for x in r), free_worst=max(x["free_move_max_mm"] for x in r), free_median=float(np.median([x["free_move_max_mm"] for x in r])),
                              head_worst=max(x["head_mm"] for x in r), other_hand_worst=max(x["other_hand_mm"] for x in r), body_worst=max(x["body_move_mm"] for x in r),
                              limit_max_fraction=max(x["limits"]["max_fraction"] for x in r), n_at_limit=sum(len(x["limits"]["at_limit"]) for x in r), n_over10=sum(1 for x in r if x["miss_rig_mm"] > 10),
                              ms_solve_median=float(np.median([x["ms_solve_median"] for x in r])), ms_solve_worst=max(x["ms_solve_max"] for x in r),
                              ms_step_median=float(np.median([x["ms_step_median"] for x in r])), ms_step_worst=max(x["ms_step_max"] for x in r), stage_max=max([x["stage_max"] or 0 for x in r]))
    # overall timing
    allr = {sol: [x for rows in res.values() for x in rows if x["solver"] == sol] for sol in ("old", "puppet")}
    o["_timing"] = {sol: dict(step_median_of_medians=float(np.median([x["ms_step_median"] for x in v])), step_worst=max(x["ms_step_max"] for x in v), solve_median_of_medians=float(np.median([x["ms_solve_median"] for x in v])),
                              solve_worst=max(x["ms_solve_max"] for x in v), n_drags=len(v)) for sol, v in allr.items()}
json.dump(out, open(W + "SUMMARY_STAGE2_%s.json" % tag, "w"), indent=1)
order = ["S%d" % i for i in range(1, 9)] + ["N%d" % i for i in range(1, 11)]
for kind in ("rigify", "plain"):
    print("==", kind)
    print("%-4s %-6s %7s %7s %7s %7s %6s %6s %5s %5s %6s %6s" % ("scn", "solver", "missW", "miss>10", "pinW", "freeW", "freeMd", "hdW", "lim", "n@lim", "stepMd", "stepW"))
    for sn in order:
        for sol in ("old", "puppet"):
            d = out[kind][sn][sol]; print("%-4s %-6s %7.1f %7d %7.2f %7.0f %6.0f %6.0f %5.2f %5d %6.1f %6.1f" % (sn, sol, d["miss_worst"], d["n_over10"], d["pin_worst"], d["free_worst"], d["free_median"], d["head_worst"], d["limit_max_fraction"], d["n_at_limit"], d["ms_step_median"], d["ms_step_worst"]))
    print(out[kind]["_timing"])
