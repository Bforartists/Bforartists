# RK1: rk_bat.py <off> <on>  the T01-T17 battery with the setting ON against OFF, drag by drag, split by what the level solve did in that drag:
#   "K1" = the level solve ran in this drag (k1_calls > 0), "inherited" = it did not run, but the drag starts from a different pose (an earlier drag of the task used it), "identical" = every frame equal
import json, sys, numpy as np
off, on = sys.argv[1:3]; KEYS = dict(pops=0, slip_max_mm=0.1, miss_release_mm=3.0, lim_max_deg=0.5, stretch_max_mm=0.5, pop_max_mm=10.0)
cls = {c: {k: [0, 0] for k in KEYS} for c in ("K1", "inherited")}; cnt = dict(K1=0, inherited=0, identical=0); rows = []
for rg in ("plain", "rigify"):
    A = json.load(open("out/%s/r_%s_v53_%s.json" % (off, rg, rg)))["tasks"]; B = json.load(open("out/%s/r_%s_v53_%s.json" % (on, rg, rg)))["tasks"]
    RA = np.load("out/%s/raw_%s_v53_%s.npz" % (off, rg, rg)); RB = np.load("out/%s/raw_%s_v53_%s.npz" % (on, rg, rg))
    Ak = {(t["task"], t["route"]): t for t in A}
    for tb in B:
        ta = Ak[(tb["task"], tb["route"])]
        for i, (da, db) in enumerate(zip(ta["drags"], tb["drags"])):
            key = "%s|%s|%d" % (ta["task"].split()[0], ta["route"], i)
            same = all(np.array_equal(RA[k], RB[k]) for k in RA.files if k.startswith(key + "##") and k.split("##")[1] not in ("t0", "t1", "ms"))
            c = "K1" if db.get("k1_calls", 0) > 0 else ("identical" if same else "inherited"); cnt[c] += 1
            if c == "identical": continue
            flags = []
            for k, tol in KEYS.items():
                a = da.get(k) or 0.0; b = db.get(k) or 0.0
                if b > a + tol: cls[c][k][1] += 1; flags.append("%s %.1f>%.1f" % (k, b, a))
                elif b < a - tol: cls[c][k][0] += 1
            rows.append("%s %s %s drag %d [%s, %d level-solve calls]: %s" % (rg, ta["task"][:3], ta["route"], i, c, db.get("k1_calls", 0), "; ".join(flags) if flags else "no flag worse"))
print("drags:", cnt)
for c in ("K1", "inherited"): print("  %-9s better / worse per flag:" % c, {k: tuple(v) for k, v in cls[c].items()})
print("\n".join(rows))
