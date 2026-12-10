"""VAR summary of rvw_cr.py task runs (own code, after v5_3/review/scripts/sumw.py): per task, aggregated over drags and the two routes.
usage: python sumcr.py <results dir> <tag> [<tag> ...]   (tag = the file tag: r_<kind>_v53_<tag>.json). Prints markdown and writes tasks_<tag>.md next to the json."""
import sys, json, glob, os
import numpy as np
OD = sys.argv[1]; TAGS = sys.argv[2:]
def load(tag):
    f = glob.glob(os.path.join(OD, "r_*_v53_%s.json" % tag))[0]; return json.load(open(f))
def P(dr): return np.array(dr["P1"])
ALL = {}
for tag in TAGS:
    d = load(tag); lines = ["### %s" % tag, "", "| task | pops all (in reach / out / lagging) | worst pop mm (in reach) | elbow pops | slip mm | miss mm | free mm | route A-B mm | lag ms p95 / max | behind live mm p95 / max | shown vs exact p95 / max | twitch mm | rel jump mm | step ms med / p95 / max | work/event p95 / max, >33 ms % | write rounds med / p95 / max | rig vs solver gap mm med / max | pin capture offset / first-frame slip mm | unfollowed (n, max mm) | overridden |", "|" + "---|" * 20]
    res = {}
    for t in d.get("tasks", []): res.setdefault(t["task"], {})[t["route"]] = t["drags"]
    tot = dict(pops=0, pin=0, pout=0, plag=0, el=0, n=0, unf=0); rounds_all = []; steps_all = []; slip_all = []; caps = []; ov = set(); unfj = set(); mx = {}
    for task in sorted(res):
        tr = res[task]; drs = [dd for rt in tr for dd in tr[rt]]; g = lambda k: [x[k] for x in drs]
        route = max(float(np.linalg.norm(P(a) - P(b), axis=1).max()) for a, b in zip(tr["A"], tr["B"])) if "A" in tr and "B" in tr else None
        vx = [x["shown_vs_exact"] for x in drs if x.get("shown_vs_exact")]
        rd = [x["rounds"] for x in drs]; gp = [x["gap_mm"] for x in drs]
        unf_n = sum(x["unf_during"]["n"] for x in drs); unf_max = max(x["unf_during"]["max_mm"] for x in drs); ovs = sorted(set(c for x in drs for c in (x.get("overridden") or [])))
        row = [task[:3], "%d (%d / %d / %d)" % (sum(g("pops")), sum(g("pops_in_reach")), sum(g("pops_out")), sum(g("pops_lag"))), "%.0f (%.0f)" % (max(g("pop_max_mm")), max(g("pop_max_in_reach"))), "%d" % sum(g("pops_elbow")),
               "%.2f" % max(g("slip_max_mm")), "%.1f" % max(g("miss_release_mm")), "%.0f" % max(g("free_moved_mm")), "-" if route is None else "%.1f" % route,
               "%.0f / %.0f" % (max(x["lag_ms"]["p95"] for x in drs), max(x["lag_ms"]["max"] for x in drs)), "%.0f / %.0f" % (max(x["behind_live_mm"]["p95"] for x in drs), max(x["behind_live_mm"]["max"] for x in drs)),
               "%.0f / %.0f" % (max([v["p95"] for v in vx], default=0), max([v["max"] for v in vx], default=0)), "%.0f" % max(g("twitch_max_mm")), "%.1f" % max(g("release_jump_mm")),
               "%.1f / %.1f / %.1f" % (float(np.median([x["step_ms"]["median"] for x in drs])), max(x["step_ms"]["p95"] for x in drs), max(x["step_ms"]["max"] for x in drs)),
               "%.0f / %.0f, %.0f" % (max(x["work_per_event_ms"]["p95"] for x in drs), max(x["work_per_event_ms"]["max"] for x in drs), 100 * float(np.mean(g("over33_frac")))),
               "%.1f / %.0f / %d" % (float(np.mean([r["mean"] for r in rd])), max(r["p95"] for r in rd), max(r["max"] for r in rd)), "%.2f / %.1f" % (max(x["median"] for x in gp), max(x["max"] for x in gp)),
               "%.1f / %.1f" % (max(g("cap_off_mm")), max(g("slip_first_mm"))), "%d, %.1f" % (unf_n, unf_max), ",".join(ovs) or "-"]
        lines.append("| " + " | ".join(row) + " |")
        tot["pops"] += sum(g("pops")); tot["pin"] += sum(g("pops_in_reach")); tot["pout"] += sum(g("pops_out")); tot["plag"] += sum(g("pops_lag")); tot["el"] += sum(g("pops_elbow")); tot["unf"] += unf_n
        rounds_all += [x["rounds"] for x in drs]; steps_all += [x["step_ms"] for x in drs]; unfj |= set(j for x in drs for j in x["unf_during"]["joints"]); ov |= set(ovs)
        mx[task[:3]] = dict(pops=sum(g("pops")), pin=sum(g("pops_in_reach")), worst_in=max(g("pop_max_in_reach")))
    lines.append("| **all** | %d (%d / %d / %d) | | %d | | | | | | | | | | median of medians %.1f, p95 max %.1f, max %.1f | | rounds mean %.2f, p95 max %.0f, max %d | | | %d unfollowed moves; joints %s | %s |" % (
        tot["pops"], tot["pin"], tot["pout"], tot["plag"], tot["el"], float(np.median([s["median"] for s in steps_all])), max(s["p95"] for s in steps_all), max(s["max"] for s in steps_all),
        float(np.mean([r["mean"] for r in rounds_all])), max(r["p95"] for r in rounds_all), max(r["max"] for r in rounds_all), tot["unf"], sorted(unfj), sorted(ov)))
    txt = "\n".join(lines); print(txt); print()
    open(os.path.join(OD, "tasks_%s.md" % tag), "w").write(txt)
