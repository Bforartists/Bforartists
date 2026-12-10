"""summary table of rvc.py tasks results. usage: python sumrc.py <result json> [out.md]"""
import sys, json
import numpy as np
d = json.load(open(sys.argv[1])); rows = d["tasks"]
by = {}
for t in rows: by.setdefault(t["task"], {})[t["route"]] = t["drags"]
P = lambda dr: np.array(dr["P1"])
L = ["| task | pops all (in reach / out / lag) | worst pop mm (in reach) | elbow pops | pin slip rig / solver mm | pin capture offset mm | miss mm | free moved mm | route A-B mm | lag ms p95 / max | behind live mm p95 / max | shown vs exact p95 / max | twitch mm | release jump | step ms med / p95 / max | write rounds med / mean / max | rig-solver gap p95 / max mm | body ctl mm / deg (max) | knee bend max / knee fwd min mm | unfollowed moves |", "|" + "---|" * 20]
tot = dict(pops=0, pin=0, pout=0, plag=0, steps=0, rounds=0, unf=0, el=0)
allstep = []; allrounds = {}
for t, tr in by.items():
    drs = [x for rt in tr for x in tr[rt]]; g = lambda k: [x[k] for x in drs]
    route = max(float(np.linalg.norm(P(a) - P(b), axis=1).max()) for a, b in zip(tr["A"], tr["B"])) if "A" in tr and "B" in tr else None
    vx = [x["shown_vs_exact"] for x in drs if x.get("shown_vs_exact")]
    st = np.concatenate([[x["step_ms"]["median"]] * x["step_ms"]["n"] for x in drs]); 
    tot["pops"] += sum(g("pops")); tot["pin"] += sum(g("pops_in_reach")); tot["pout"] += sum(g("pops_out")); tot["plag"] += sum(g("pops_lag")); tot["el"] += sum(g("pops_elbow")); tot["unf"] += sum(g("unfollowed_moves"))
    for x in drs:
        for r, n in x["rounds"]["hist"].items(): allrounds[int(r)] = allrounds.get(int(r), 0) + n
    L.append("| %s | %d (%d / %d / %d) | %.0f (%.0f) | %d | %.1f / %.2f | %.1f | %.1f | %.0f | %s | %.0f / %.0f | %.0f / %.0f | %s / %s | %.0f | %.1f | %.1f / %.1f / %.1f | %.0f / %.1f / %.0f | %.1f / %.1f | %.0f / %.0f | %.0f / %.0f | %d |" % (
        t[:3] + t[3:].replace("|", "/"), sum(g("pops")), sum(g("pops_in_reach")), sum(g("pops_out")), sum(g("pops_lag")), max(g("pop_max_mm")), max(g("pop_max_in_reach")), sum(g("pops_elbow")), max(g("slip_max_mm")), max(g("solver_slip_max_mm")), max(g("cap_off_mm")),
        max(g("miss_release_mm")), max(g("free_moved_mm")), "-" if route is None else "%.1f" % route, max(x["lag_ms"]["p95"] for x in drs), max(x["lag_ms"]["max"] for x in drs), max(x["behind_live_mm"]["p95"] for x in drs), max(x["behind_live_mm"]["max"] for x in drs),
        "%.0f" % max(v["p95"] for v in vx) if vx else "-", "%.0f" % max(v["max"] for v in vx) if vx else "-", max(g("twitch_max_mm")), max(g("release_jump_mm")),
        float(np.median([x["step_ms"]["median"] for x in drs])), max(x["step_ms"]["p95"] for x in drs), max(x["step_ms"]["max"] for x in drs),
        float(np.median([x["rounds"]["median"] for x in drs])), float(np.mean([x["rounds"]["mean"] for x in drs])), max(x["rounds"]["max"] for x in drs), max(x["gap_mm"]["p95"] for x in drs), max(x["gap_mm"]["max"] for x in drs),
        max(g("body_mm")), max(g("body_deg")), max(g("knee_bend_max")), min(g("knee_fwd_min_mm")), sum(g("unfollowed_moves"))))
L.append("\nall: pops %d (in reach %d, out %d, lagging %d), elbow pops %d, unfollowed moves %d; write rounds histogram %s" % (tot["pops"], tot["pin"], tot["pout"], tot["plag"], tot["el"], tot["unf"], dict(sorted(allrounds.items()))))
print("\n".join(L))
if len(sys.argv) > 2: open(sys.argv[2], "w").write("\n".join(L))
