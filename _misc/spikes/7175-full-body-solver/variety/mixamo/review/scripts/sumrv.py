"""summary of reviewer runs: python sumrv.py <json> [<json> ...]  (per task: pops, in reach, worst in-reach mm, worst miss, vs exact max, release vs exact, slip, free moved; knee; revisit; harm)"""
import json, sys
for f in sys.argv[1:]:
    r = json.load(open(f)); print("==", f.split("/")[-1], r.get("errors", ""))
    tot = dict(p=0, pin=0, pm=0, pms=0, mr=0, ms=0)
    for t in r.get("tasks", []):
        d = t["drags"]; vx = max([(x["shown_vs_exact"] or {}).get("max", 0) for x in d]); rvx = max([x["release_vs_exact_mm"] or 0 for x in d])
        p = sum(x["pops"] for x in d); pin = sum(x["pops_in_reach"] for x in d); pm = max(x["pop_max_in_reach"] for x in d)
        mr = sum(x.get("pops_mm_rig", 0) for x in d); ms = sum(x.get("pops_mm_sol", 0) for x in d)
        tot["p"] += p; tot["pin"] += pin; tot["pm"] = max(tot["pm"], pm); tot["mr"] += mr; tot["ms"] += ms
        print("%-5s %s pops %2d in %2d worst_in %5.1f | mm-rule rig %2d sol %2d | miss %s | vx_max %6.1f rel_vx %5.2f | slip %4.1f free %5.0f gap %5.1f unf %d" % (t["task"][:4], t["route"], p, pin, pm, mr, ms,
              "/".join("%.0f" % x["miss_release_mm"] for x in d), vx, rvx, max(x["slip_max_mm"] for x in d), max(x["free_moved_mm"] for x in d), max(x["gap_mm"]["max"] for x in d), sum(x["n_unfollowed"] for x in d)))
    if r.get("tasks"): print("TOTAL pops %(p)d in reach %(pin)d worst in reach %(pm).1f | mm-rule rig %(mr)d solver %(ms)d" % tot)
    for k in r.get("knee", []): print("KNEE %-50s knee %5.1f->%5.1f (min %5.1f) side/fwd %s->%s miss %5.1f pops %d/%d max %.1f" % (k["case"][:50], k["knee_deg_start"], k["knee_deg_end"], k["knee_deg_min_over_frames"], k["knee_side_fwd_mm_start"], k["knee_side_fwd_mm_end"], k["miss"], k["pops"], k["pops_in_reach"], k["pop_max"]))
    for k in r.get("revisit", []): print("REVISIT %-28s arrival1v2 %6.2f polished1v2 %6.2f detour_vs_oneway %6.2f missB %5.1f" % (k["case"], k["B_arrival_1_vs_2"], k["B_polished_1_vs_2"], k["release_detour_vs_oneway"], k["miss_B"]))
    h = r.get("harm")
    if h:
        for k in h["touch"]: print("TOUCH", k)
        for k in h["cancel"]: print("CANCEL", k["dragged"], k["how"], k["cancel_mesh_mm"])
        for k in h["repeat"]: print("REPEAT", k)
        for k in h["keyed"]: print("KEYED", k["how"], k["keyed_frames_mm"], k["after_last_key_max"])
