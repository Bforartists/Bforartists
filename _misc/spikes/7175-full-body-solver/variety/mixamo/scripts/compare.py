import sys, json
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/mixamo/scripts"))
import sum_tasks as S
V = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/mixamo/results/")
_, mx = S.load(V + "tasks2/r_mixamo_v53_all2.json"); _, rg = S.load(V + "tasks_rigify/r_rigify_v53_all.json"); _, bare = S.load(V + "bare/r_plain_v53_all.json"); _, ik = S.load(V + "ik/r_mixamo_v53_ik.json")
REVIEW_RG = dict(T01=(3, 0, 0), T02=(9, 31, 52), T03=(8, 31, 45), T04=(0, 0, 0), T05=(0, 0, 0), T06=(6, 40, 0), T07=(7, 8, 0), T08=(1, 4, 0), T09=(21, 47, 0), T10=(0, 0, 0), T11=(0, 0, 0), T12=(4, 31, 0), T13=(7, 15, 0), T14=(6, 8, 0), T15=(0, 0, 0), T16=(6, 0, 0))   # REVIEW.md v5.3 Rigify: pops, worst in reach, worst call ms
fm = lambda x, f="%.1f": "-" if x is None else f % x
L = ["| task | pops Mixamo FK / IK / bare | pops Rigify (mine / REVIEW) | in-reach pops Mixamo / Rigify | worst in-reach pop mm Mx / Rg | pin slip mm Mx / Rg | rounds mean (max) Mx / Rg | rig-vs-solver gap max mm Mx / Rg | unfollowed moves Mx / Rg | step ms median / p95 Mx | step ms median / p95 Rg | miss mm Mx / Rg |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
tot = dict(mx=[0, 0], rg=[0, 0], ik=0, bare=0)
for t in sorted(mx):
    k = t.split()[0]
    a = S.row(mx[t]); b = S.row(rg[t]); c = S.row(ik[t]); d = S.row(bare[t]); rv = REVIEW_RG.get(k)
    L.append("| %s | %d / %d / %d | %d / %s | %d / %d | %.0f / %.0f | %.1f / %.1f | %.2f (%d) / %.2f (%d) | %.2f / %.1f | %d / %d | %.1f / %.1f | %.1f / %.1f | %.0f / %.0f |" % (t[:30], a["pops"], c["pops"], d["pops"], b["pops"], rv[0] if rv else "-", a["pin"], b["pin"], a["pmax_in"], b["pmax_in"], a["slip"], b["slip"], a["rounds_mean"], a["rounds_max"], b["rounds_mean"], b["rounds_max"], a["gap_max"], b["gap_max"], a["unf"], b["unf"], a["s_med"], a["s95"], b["s_med"], b["s95"], a["miss"], b["miss"]))
    if k != "T17":
        tot["mx"][0] += a["pops"]; tot["mx"][1] += a["pin"]; tot["rg"][0] += b["pops"]; tot["rg"][1] += b["pin"]; tot["ik"] += c["pops"]; tot["bare"] += d["pops"]
L.append("\nTotals T01-T16: Mixamo FK pops %d (in reach %d), Mixamo IK pops %d, bare skeleton pops %d, Rigify (mine) pops %d (in reach %d), Rigify REVIEW pops 86 (in reach 45)." % (tot["mx"][0], tot["mx"][1], tot["ik"], tot["bare"], tot["rg"][0], tot["rg"][1]))
open(V + "COMPARE_TASKS.md", "w", encoding="utf8").write("\n".join(L)); print("\n".join(L))
for nm, dd in (("mixamo FK", mx), ("mixamo IK", ik), ("rigify", rg), ("bare", bare)):
    allr = {}
    for t in dd:
        if t.startswith("T17"): continue
        for dr in [x for rt in dd[t].values() for x in rt]:
            for r, c in dr["rounds_hist"].items(): allr[int(r)] = allr.get(int(r), 0) + c
    n = sum(allr.values()); print(nm, "write rounds hist", dict(sorted(allr.items())), "mean %.2f" % (sum(r * c for r, c in allr.items()) / n), "share 1 round %.0f%%" % (100 * allr.get(1, 0) / n))
