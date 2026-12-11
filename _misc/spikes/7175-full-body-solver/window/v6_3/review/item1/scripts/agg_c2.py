import json, sys, numpy as np, glob
def exits_of(sq, dead):
    ex = []; ip = False
    for i, s in enumerate(sq):
        ins = s["r_px"] < dead
        if ip and not ins: ex.append(i)
        ip = ins
    return ex
for f in sorted(glob.glob(sys.argv[1] + "/c2_*/c2_*.json")):
    d = json.load(open(f)); ex = d["extra"]
    pm = max(e["mm"] for e in ex if e["test"] == "press no move"); es = max(e["mm"] for e in ex if e["test"] == "esc"); ud = max(e["n"] for e in ex if e["test"].startswith("release"))
    exjump = []; nb = []; dang = []; hold_in = []
    for r in d["rows"]:
        if "seq" not in r: continue
        sq = r["seq"]; e = exits_of(sq, r["dead_px"])
        for i in e:
            exjump.append(sq[i]["step_mm"]); dang.append(abs(sq[i]["cwo"] - sq[i - 1]["cwo"]))
            # neighbours: the sample before the zone and the one after the exit
            nb += [sq[j]["step_mm"] for j in (i + 1, i + 2) if j < len(sq)]
    print("%-34s rows %3d exits %3d | exit-sample step mm max %.2f (neighbours after exit: median %.2f max %.2f) | angle change at exit max %.2f deg | press-no-move max %.1f mm | esc max %.3f mm | tool undo pushes %d" % (f.split("/")[-1], len(d["rows"]), len(exjump), max(exjump) if exjump else -1, np.median(nb) if nb else -1, max(nb) if nb else -1, max(dang) if dang else -1, pm, es, ud))
