import json, sys, numpy as np, os
def exits_of(sq, dead):
    ex = []; ip = False
    for i, s in enumerate(sq):
        ins = s["r_px"] < dead
        if ip and not ins: ex.append(i)
        ip = ins
    return ex
print("%-9s %-3s | %7s %6s %7s | %-28s | %-30s | %s" % ("rig", "ver", "nomove", "esc", "undo", "exit-sample jump mm (max/med)", "neighbour steps after exit mm (med/max)", "bone angle change in the exit sample deg (max)"))
for k in ("plain", "rigify", "tentacle"):
    for V in "ABC":
        f = "out/c2%s_%s/c2_%s_%s.json" % (V, k, k, "old" if V == "A" else "new")
        if not os.path.exists(f): continue
        d = json.load(open(f)); ex = d["extra"]
        pm = max(e["mm"] for e in ex if e["test"] == "press no move"); es = max(e["mm"] for e in ex if e["test"] == "esc"); ud = max(e["n"] for e in ex if e["test"].startswith("release"))
        ej = []; nb = []; da = []
        for r in d["rows"]:
            if "seq" not in r: continue
            sq = r["seq"]
            for i in exits_of(sq, r["dead_px"]):
                ej.append(sq[i]["step_mm"]); da.append(abs(sq[i]["cwo"] - sq[i - 1]["cwo"])); nb += [sq[j]["step_mm"] for j in (i + 1, i + 2) if j < len(sq)]
        print("%-9s %-3s | %7.1f %6.3f %7d | %6.2f / %-6.2f (n=%3d)    | %6.2f / %-6.2f                | %.2f" % (k, V, pm, es, ud, max(ej) if ej else -1, np.median(ej) if ej else -1, len(ej), np.median(nb) if nb else -1, max(nb) if nb else -1, max(da) if da else -1))
