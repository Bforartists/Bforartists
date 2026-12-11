import json, sys, numpy as np, os
def ramp(r, grp="hips"):
    st = np.array(r["groups"][grp]["step"]); n = len(st)
    if n < 10: return None
    plateau = float(np.median(st[int(n * 0.7):]))
    if plateau < 1.0: return dict(plateau=plateau)
    sm = np.convolve(st, np.ones(3) / 3, mode="same")
    t10 = next((i for i, x in enumerate(sm) if x > 0.1 * plateau), None); t90 = next((i for i, x in enumerate(sm) if x > 0.9 * plateau), None)
    jump = float(np.max(np.diff(st)) / plateau)
    return dict(plateau=round(plateau, 1), t10=t10, t90=t90, ramp_steps=None if t10 is None or t90 is None else t90 - t10, max_rate_jump=round(jump, 2), first_move=next((i for i, x in enumerate(st) if x > 0.5), None))
if __name__ == "__main__":
    pulls = sys.argv[1].split(","); labs = sys.argv[2:]
    for rg in ("plain", "rigify"):
        for l in labs:
            f = "out/%s/r_%s_v53_%s.json" % (l, rg, rg)
            if not os.path.exists(f): continue
            R = {r["name"]: r for r in json.load(open(f))["pulls"]}
            for p in pulls:
                if p in R: print("%-6s %-14s %-16s" % (rg, l, p), ramp(R[p]), "head", ramp(R[p], "neckhead"), "pops", R[p]["pops"])
