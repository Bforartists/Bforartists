"""summarise the animator tasks: per rig, task and version. usage: python sumtasks.py <out dir> [md]"""
import sys, json, glob, os
import numpy as np
OD = sys.argv[1]
VERS = ("v51", "v52", "v52pl", "v52rp")
res = {}
for f in glob.glob(os.path.join(OD, "r_*.json")):
    d = json.load(open(f)); k = (d["kind"], d["ver"])
    for t in d.get("tasks", []): res.setdefault(k, {}).setdefault(t["task"], {})[t["route"]] = t["drags"]
raw = {}
for f in glob.glob(os.path.join(OD, "raw_*.npz")):
    b = os.path.basename(f)[4:-4].split("_"); kind, ver = b[0], b[1]; z = np.load(f)
    for key in z.files:
        task, field = key.split("##"); raw.setdefault((kind, ver), {}).setdefault(task, {})[field] = z[key]


def P(dr): return np.array(dr["P1"])


lines = []
score = {}
for kind in ("plain", "rigify"):
    tasks = sorted(set(res.get((kind, "v51"), {})) | set(res.get((kind, "v52"), {})))
    lines.append("\n### %s\n" % kind)
    lines.append("| task | ver | pops (in reach / out / lagging) | worst pop mm / deg | pin slip mm (max during) | miss at release mm (worst drag) | free parts moved mm (worst drag) | route A vs B mm (worst drag) | step ms med / p95 / max | settle ms p95 / max | release jump mm |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for t in tasks:
        for ver in VERS:
            tr = res.get((kind, ver), {}).get(t)
            if not tr: continue
            drs = [d for rt in tr for d in tr[rt]]
            npop = sum(d["pops"] for d in drs); pin = sum(d["pops_in_reach"] for d in drs); pout = sum(d["pops_out"] for d in drs); plag = sum(d["pops_lag"] for d in drs)
            pmax = max(d["pop_max_mm"] for d in drs); pdeg = max(d["pop_max_deg"] for d in drs)
            slip = max(d["slip_max_mm"] for d in drs); miss = max(d["miss_release_mm"] for d in drs); free = max(d["free_moved_mm"] for d in drs)
            rjump = max(d["release_jump_mm"] for d in drs)
            route = None
            if "A" in tr and "B" in tr: route = max(float(np.abs(P(a) - P(b)).max() if False else np.linalg.norm(P(a) - P(b), axis=1).max()) for a, b in zip(tr["A"], tr["B"]))
            ms = []; sms = []
            for key, v in raw.get((kind, ver), {}).items():
                if key.split("|")[0] == t.split()[0]:
                    kd = v["kind"]; ms += list(v["ms"][kd != 0]); sms += list(v["ms"][kd == 0])
            ms = np.array(ms); sms = np.array(sms)
            row = dict(pops=npop, pin=pin, pout=pout, plag=plag, pmax=pmax, pdeg=pdeg, slip=slip, miss=miss, free=free, route=route, ms=ms, sms=sms, rjump=rjump,
                       miss_drags=[d["miss_release_mm"] for d in drs], free_drags=[d["free_moved_mm"] for d in drs])
            score.setdefault(kind, {}).setdefault(t, {})[ver] = row
            lines.append("| %s | %s | %d (%d / %d / %d) | %.0f / %.0f | %.2f | %.1f | %.0f | %s | %.1f / %.1f / %.1f | %s | %.2f |" % (
                t, ver, npop, pin, pout, plag, pmax, pdeg, slip, miss, free, "%.1f" % route if route is not None else "-", np.median(ms), np.percentile(ms, 95), ms.max(),
                ("%.1f / %.1f" % (np.percentile(sms, 95), sms.max())) if sms.size else "-", rjump))
    # totals
    for ver in VERS:
        rows = [score[kind][t][ver] for t in score.get(kind, {}) if ver in score[kind][t]]
        if not rows: continue
        ms = np.concatenate([r["ms"] for r in rows]); sms = np.concatenate([r["sms"] for r in rows]) if any(r["sms"].size for r in rows) else np.zeros(0)
        lines.append("| **all** | %s | %d (%d / %d / %d) | %.0f | | | | | %.1f / %.1f / %.1f | %s | |" % (ver, sum(r["pops"] for r in rows), sum(r["pin"] for r in rows), sum(r["pout"] for r in rows), sum(r["plag"] for r in rows),
                                                                                       max(r["pmax"] for r in rows), np.median(ms), np.percentile(ms, 95), ms.max(), ("%.1f / %.1f" % (np.percentile(sms, 95), sms.max())) if sms.size else "-"))
print("\n".join(lines))
if len(sys.argv) > 2: open(os.path.join(OD, "tasks_table.md"), "w").write("\n".join(lines))
# per drag detail
if "-v" in sys.argv:
    for kind in ("plain", "rigify"):
        for t in sorted(res.get((kind, "v52"), {})):
            for rt in ("A", "B"):
                a = res[(kind, "v51")][t].get(rt, []); b = res[(kind, "v52")][t].get(rt, [])
                for i, (x, y) in enumerate(zip(a, b)):
                    print(kind, t[:4], rt, i, x["dragged"][:10], "pops %d/%d" % (x["pops"], y["pops"]), "popmax %.0f/%.0f" % (x["pop_max_mm"], y["pop_max_mm"]), "miss %.1f/%.1f" % (x["miss_release_mm"], y["miss_release_mm"]),
                          "free %.0f/%.0f" % (x["free_moved_mm"], y["free_moved_mm"]), "worst %s/%s" % (x["free_worst"], y["free_worst"]), "hips %.0f/%.0f chest %.0f/%.0f" % (x["hips_moved_mm"], y["hips_moved_mm"], x["chest_moved_mm"], y["chest_moved_mm"]),
                          "slip %.2f/%.2f" % (x["slip_max_mm"], y["slip_max_mm"]), "end-pose diff %.0f" % float(np.linalg.norm(np.array(x["P1"]) - np.array(y["P1"]), axis=1).max()))
