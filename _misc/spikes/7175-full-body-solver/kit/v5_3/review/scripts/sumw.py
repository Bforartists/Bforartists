"""summarise the window-simulated tasks (rvw.py tasks) per rig, task and version. usage: python sumw.py <out dir> [vers=v51,v52,v53] [md]"""
import sys, json, glob, os
import numpy as np
OD = sys.argv[1]
VERS = next((a.split("=")[1].split(",") for a in sys.argv if a.startswith("vers=")), ["v51", "v52", "v53"])
res = {}
for f in glob.glob(os.path.join(OD, "r_*.json")):
    d = json.load(open(f)); k = (d["kind"], d["ver"] if "tag" not in d.get("opt", {}) or d["opt"]["tag"] == "all" else d["ver"] + "_" + d["opt"]["tag"])
    for t in d.get("tasks", []): res.setdefault(k, {}).setdefault(t["task"], {})[t["route"]] = t["drags"]
vers_present = sorted(set(k[1] for k in res))
VERS = [v for v in VERS if v in vers_present] + [v for v in vers_present if v not in VERS and any(a == "all" for a in sys.argv)]


def P(dr): return np.array(dr["P1"])


lines = []; tot = {}
for kind in ("plain", "rigify"):
    tasks = sorted(set().union(*[set(res.get((kind, v), {})) for v in VERS]))
    lines.append("\n### %s\n" % kind)
    lines.append("| task | ver | pops all (in reach / out / lagging) | worst pop mm (in reach) | elbow pops | slip mm | lim deg | miss mm | free mm | route A-B mm | lag ms p95 / max | behind live mm p95 / max | shown vs exact mm p95 / max | twitch mm / last ms | release jump mm | work/event ms p95 / max, >33 ms % |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for t in tasks:
        for ver in VERS:
            tr = res.get((kind, ver), {}).get(t)
            if not tr: continue
            drs = [d for rt in tr for d in tr[rt]]
            g = lambda k_: [d[k_] for d in drs]
            npop = sum(g("pops")); pin = sum(g("pops_in_reach")); pout = sum(g("pops_out")); plag = sum(g("pops_lag"))
            route = None
            if "A" in tr and "B" in tr: route = max(float(np.linalg.norm(P(a) - P(b), axis=1).max()) for a, b in zip(tr["A"], tr["B"]))
            vx = [d["shown_vs_exact"] for d in drs if d.get("shown_vs_exact")]
            row = dict(pops=npop, pin=pin, pout=pout, plag=plag, pmax=max(g("pop_max_mm")), pmax_in=max(g("pop_max_in_reach")), elbow=sum(g("pops_elbow")), slip=max(g("slip_max_mm")), lim=max(g("lim_max_deg")),
                       miss=max(g("miss_release_mm")), free=max(g("free_moved_mm")), route=route, lag95=max(d["lag_ms"]["p95"] for d in drs), lagmax=max(d["lag_ms"]["max"] for d in drs),
                       live95=max(d["behind_live_mm"]["p95"] for d in drs), livemax=max(d["behind_live_mm"]["max"] for d in drs),
                       vx95=max([v["p95"] for v in vx], default=None), vxmax=max([v["max"] for v in vx], default=None), tw=max(g("twitch_max_mm")), twms=max(g("twitch_last_ms")), rj=max(g("release_jump_mm")),
                       w95=max(d["work_per_event_ms"]["p95"] for d in drs), wmax=max(d["work_per_event_ms"]["max"] for d in drs), o33=float(np.mean([d["over33_frac"] for d in drs])),
                       lag100=sum(g("lag_over100")), steps=sum(g("steps")), ev=sum(g("events")))
            tot.setdefault((kind, ver), []).append(row)
            f = lambda x, fmt="%.0f": "-" if x is None else fmt % x
            lines.append("| %s | %s | %d (%d / %d / %d) | %.0f (%.0f) | %d | %.2f | %.2f | %.1f | %.0f | %s | %.0f / %.0f | %.0f / %.0f | %s / %s | %.0f / %.0f | %.1f | %.0f / %.0f, %.0f |" % (
                t[:3], ver, npop, pin, pout, plag, row["pmax"], row["pmax_in"], row["elbow"], row["slip"], row["lim"], row["miss"], row["free"], f(route, "%.1f"), row["lag95"], row["lagmax"],
                row["live95"], row["livemax"], f(row["vx95"]), f(row["vxmax"]), row["tw"], row["twms"], row["rj"], row["w95"], row["wmax"], 100 * row["o33"]))
    for ver in VERS:
        rows = [r for r in tot.get((kind, ver), [])]
        if not rows: continue
        lines.append("| **all** | %s | %d (%d / %d / %d) | %.0f (%.0f) | %d | %.2f | %.2f | | | | lag>100ms: %d events | | max %s | max %.0f | max %.1f | >33 ms mean %.1f %% |" % (
            ver, sum(r["pops"] for r in rows), sum(r["pin"] for r in rows), sum(r["pout"] for r in rows), sum(r["plag"] for r in rows), max(r["pmax"] for r in rows), max(r["pmax_in"] for r in rows),
            sum(r["elbow"] for r in rows), max(r["slip"] for r in rows), max(r["lim"] for r in rows), sum(r["lag100"] for r in rows), "%.0f" % max([r["vxmax"] for r in rows if r["vxmax"] is not None], default=0) if any(r["vxmax"] is not None for r in rows) else "-",
            max(r["tw"] for r in rows), max(r["rj"] for r in rows), 100 * float(np.mean([r["o33"] for r in rows]))))
print("\n".join(lines))
if "md" in sys.argv: open(os.path.join(OD, "tasks_table.md"), "w").write("\n".join(lines))
