"""scorecard v5.2 against v5.3 per task, both rigs, from out/<dir>/r_<kind>_<ver>_all.json + raw_*.npz. usage: python sum53.py <out dir> [md file]"""
import sys, json, os
import numpy as np
OD = sys.argv[1]
VERS = ("v52", "v53")
res = {}; raw = {}
for kind in ("plain", "rigify"):
    for ver in VERS:
        f = os.path.join(OD, "r_%s_%s_all.json" % (kind, ver))
        if not os.path.exists(f): continue
        d = json.load(open(f))
        for t in d["tasks"]: res.setdefault((kind, ver), {}).setdefault(t["task"], {})[t["route"]] = t["drags"]
        z = np.load(os.path.join(OD, "raw_%s_%s_all.npz" % (kind, ver)))
        for key in z.files:
            task, field = key.split("##"); raw.setdefault((kind, ver), {}).setdefault(task, {})[field] = z[key]
lines = []; tot = {}
for kind in ("plain", "rigify"):
    lines.append("\n### %s\n" % kind)
    lines.append("| task | ver | pops (in reach / out / lagging) | worst pop mm | lag ms max (strict / attempted) | behind mm max | miss at release mm | free parts mm | route A vs B mm | pin slip mm | step ms med / p95 / max | calls > 33 ms of events |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    tasks = sorted(res.get((kind, "v53"), {}))
    for t in tasks:
        for ver in VERS:
            tr = res.get((kind, ver), {}).get(t)
            if not tr: continue
            drs = [g for rt in tr for g in tr[rt]]
            route = None
            if "A" in tr and "B" in tr: route = max(float(np.linalg.norm(np.array(a["P1"]) - np.array(b["P1"]), axis=1).max()) for a, b in zip(tr["A"], tr["B"]))
            ms = np.concatenate([v["ms"][v["kind"] != 0] for k_, v in raw[(kind, ver)].items() if k_.split("|")[0] == t.split()[0]]) if (kind, ver) in raw else np.zeros(1)
            row = dict(pops=sum(g["pops"] for g in drs), pin=sum(g["pops_in_reach"] for g in drs), pout=sum(g["pops_out"] for g in drs), plag=sum(g["pops_lag"] for g in drs), pmax=max(g["pop_max_mm"] for g in drs),
                       lag=max(g["lag_ms_max"] for g in drs), att=max(g["lag_att_ms_max"] for g in drs), lagmm=max(g["lag_mm_max"] for g in drs), miss=max(g["miss_release_mm"] for g in drs), free=max(g["free_moved_mm"] for g in drs),
                       slip=max(g["slip_max_mm"] for g in drs), o33=float(np.mean([g["over33_frac"] for g in drs])), route=route, ms=ms)
            tot.setdefault((kind, ver), []).append(row)
            lines.append("| %s | %s | %d (%d / %d / %d) | %.0f | %.0f / %.0f | %.0f | %.1f | %.0f | %s | %.2f | %.1f / %.1f / %.1f | %.0f %% |" % (
                t.split(" ", 1)[0] + " " + t.split(" ", 1)[1][:34], ver, row["pops"], row["pin"], row["pout"], row["plag"], row["pmax"], row["lag"], row["att"], row["lagmm"], row["miss"], row["free"],
                "%.1f" % route if route is not None else "-", row["slip"], np.median(ms), np.percentile(ms, 95), ms.max(), 100 * row["o33"]))
    for ver in VERS:
        rows = tot.get((kind, ver), [])
        if not rows: continue
        ms = np.concatenate([r["ms"] for r in rows])
        lines.append("| **all 16** | %s | %d (%d / %d / %d) | %.0f | %.0f / %.0f | %.0f | | | | | %.1f / %.1f / %.1f | %.0f %% |" % (ver, sum(r["pops"] for r in rows), sum(r["pin"] for r in rows), sum(r["pout"] for r in rows), sum(r["plag"] for r in rows),
                                                                                  max(r["pmax"] for r in rows), max(r["lag"] for r in rows), max(r["att"] for r in rows), max(r["lagmm"] for r in rows), np.median(ms), np.percentile(ms, 95), ms.max(), 100 * np.mean([r["o33"] for r in rows])))
txt = "\n".join(lines); print(txt)
if len(sys.argv) > 2: open(sys.argv[2], "w", encoding="utf-8").write(txt)
