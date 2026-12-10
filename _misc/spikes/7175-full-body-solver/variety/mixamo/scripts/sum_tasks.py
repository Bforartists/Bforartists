"""summarise rvw_mx.py tasks: per task (both routes), per rig. usage: python sum_tasks.py <json> [<json2> ...]  -> markdown table"""
import sys, json
import numpy as np
def load(f):
    d = json.load(open(f)); out = {}
    for t in d["tasks"]: out.setdefault(t["task"], {})[t["route"]] = t["drags"]
    return d, out
def row(tr):
    drs = [d for rt in tr for d in tr[rt]]; g = lambda k: [d[k] for d in drs]
    P = lambda dr: np.array(dr["P1"])
    route = max(float(np.linalg.norm(P(a) - P(b), axis=1).max()) for a, b in zip(tr["A"], tr["B"])) if "A" in tr and "B" in tr else None
    rd = [d["rounds"] for d in drs]; gp = [d["gap_mm"] for d in drs]; st = [d["step_ms"] for d in drs]
    allr = {}
    for d in drs:
        for r, c in d["rounds_hist"].items(): allr[int(r)] = allr.get(int(r), 0) + c
    n = sum(allr.values()); meanr = sum(r * c for r, c in allr.items()) / max(n, 1)
    return dict(pops=sum(g("pops")), pin=sum(g("pops_in_reach")), pout=sum(g("pops_out")), plag=sum(g("pops_lag")), pmax_in=max(g("pop_max_in_reach")), pmax=max(g("pop_max_mm")), pdeg=max(g("pop_max_deg")),
                elbow=sum(g("pops_elbow")), slip=max(g("slip_max_mm")), slipdeg=max(g("slip_max_deg")), lim=max(g("lim_max_deg")), miss=max(g("miss_release_mm")), free=max(g("free_moved_mm")), route=route,
                lag95=max(d["lag_ms"]["p95"] for d in drs), lagmax=max(d["lag_ms"]["max"] for d in drs), live95=max(d["behind_live_mm"]["p95"] for d in drs), livemax=max(d["behind_live_mm"]["max"] for d in drs),
                tw=max(g("twitch_max_mm")), rj=max(g("release_jump_mm")), s_med=float(np.median([s["median"] for s in st])), s95=max(s["p95"] for s in st), smax=max(s["max"] for s in st),
                rounds_mean=meanr, rounds_max=max(allr) if allr else 0, rounds_hist=allr, gap_p95=max(x["p95"] for x in gp), gap_max=max(x["max"] for x in gp), unf=sum(g("n_unfollowed")),
                vx95=max([d["shown_vs_exact"]["p95"] for d in drs if d.get("shown_vs_exact")], default=None), vxmax=max([d["shown_vs_exact"]["max"] for d in drs if d.get("shown_vs_exact")], default=None),
                rel_ex=max([d["release_vs_exact_mm"] or 0 for d in drs]), over33=float(np.mean([d["over33_frac"] for d in drs])))
if __name__ == "__main__":
    for f in sys.argv[1:]:
        d, res = load(f); print("\n##", f, d["kind"], d["ver"])
        print("| task | pops (in reach/out/lag) | worst in-reach pop mm | worst pop deg | elbow pops | slip mm | miss mm | free moved mm | route A-B | lag p95/max ms | behind live p95/max | step ms med/p95/worst | rounds mean/max | gap p95/max mm | twitch | release jump | vs exact p95/max | unfollowed |")
        print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for t, tr in sorted(res.items()):
            r = row(tr); fm = lambda x, f="%.1f": "-" if x is None else f % x
            print("| %s | %d (%d/%d/%d) | %s | %s | %d | %s | %s | %s | %s | %s/%s | %s/%s | %s/%s/%s | %s/%d | %s/%s | %s | %s | %s/%s | %d |" % (t[:34], r["pops"], r["pin"], r["pout"], r["plag"], fm(r["pmax_in"], "%.0f"), fm(r["pdeg"], "%.0f"), r["elbow"], fm(r["slip"]), fm(r["miss"], "%.0f"), fm(r["free"], "%.0f"), fm(r["route"], "%.1f"),
                  fm(r["lag95"], "%.0f"), fm(r["lagmax"], "%.0f"), fm(r["live95"], "%.0f"), fm(r["livemax"], "%.0f"), fm(r["s_med"]), fm(r["s95"]), fm(r["smax"]), fm(r["rounds_mean"], "%.2f"), r["rounds_max"], fm(r["gap_p95"], "%.2f"), fm(r["gap_max"], "%.2f"), fm(r["tw"], "%.0f"), fm(r["rj"], "%.1f"), fm(r["vx95"], "%.0f"), fm(r["vxmax"], "%.0f"), r["unf"]))
