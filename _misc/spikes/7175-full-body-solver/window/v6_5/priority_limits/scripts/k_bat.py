# K1: k_bat.py <off> <on>  the T01-T17 battery with the setting ON against OFF: per drag the review's flags (pops, pin slip, miss at release, limit excess, stretch), what is flagged worse / better
import json, sys
off, on = sys.argv[1:3]; KEYS = dict(pops=0, slip_max_mm=0.1, miss_release_mm=3.0, lim_max_deg=0.5, stretch_max_mm=0.5, pop_max_mm=10.0)
tot = {k: [0, 0] for k in KEYS}; n = 0; rows = []; moved = []
for rg in ("plain", "rigify"):
    A = json.load(open("out/%s/r_%s_v53_%s.json" % (off, rg, rg)))["tasks"]; B = json.load(open("out/%s/r_%s_v53_%s.json" % (on, rg, rg)))["tasks"]
    Ak = {(t["task"], t["route"]): t for t in A}
    for tb in B:
        ta = Ak[(tb["task"], tb["route"])]
        for i, (da, db) in enumerate(zip(ta["drags"], tb["drags"])):
            n += 1; flags = []
            for k, tol in KEYS.items():
                a = da.get(k) or 0.0; b = db.get(k) or 0.0
                if b > a + tol: tot[k][1] += 1; flags.append("%s %.1f>%.1f" % (k, b, a))
                elif b < a - tol: tot[k][0] += 1
            moved.append((db.get("hips_moved_mm", 0) - da.get("hips_moved_mm", 0), db.get("head_moved_mm", 0) - da.get("head_moved_mm", 0)))
            if flags: rows.append("%s %s %s drag %d: %s" % (rg, ta["task"][:3], ta["route"], i, "; ".join(flags)))
print("drags %d; better / worse per flag:" % n, {k: tuple(v) for k, v in tot.items()}); print("\n".join(rows))
