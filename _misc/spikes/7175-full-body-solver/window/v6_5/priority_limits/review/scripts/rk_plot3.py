# RK1: rk_plot3.py <label:title> <label:title> <label:title> [pull ...]  one PNG per rig and pull in pictures/rk_<rig>_<pull>.png: three columns (e.g. OFF / builder / review), top: how far each body group moved from the press
# (dashed: how far the dragged joint misses the mouse), bottom: per mouse step movement of the head / free hands / free foot. Grey line = the limit is reached.
import json, sys, os, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
COL = dict(hips="#d62728", spine="#ff7f0e", chest="#bcbd22", neckhead="#2ca02c", shoulders="#17becf", arms="#1f77b4", legs="#9467bd")
cols = [a.split(":", 1) for a in sys.argv[1:4]]; only = set(sys.argv[4:]); os.makedirs("pictures", exist_ok=True)
for rg in ("plain", "rigify"):
    D = {l: {r["name"]: r for r in json.load(open("out/%s/r_%s_v53_%s.json" % (l, rg, rg)))["pulls2"]} for l, _ in cols}
    for nm in D[cols[0][0]]:
        if only and nm not in only: continue
        fig, ax = plt.subplots(2, 3, figsize=(17, 7.2), sharex="col")
        L = D[cols[0][0]][nm]["limit_step"] or 0
        for c, (lab, title) in enumerate(cols):
            r = D[lab][nm]; a = ax[0][c]
            ev = [0] + [k + 1 for k in r["ev_k"]] if "ev_k" in r else list(range(r["steps"] + 1))     # RK1: x = mouse events (10 mm each); a step that merged two events is drawn over 2 events
            Lr = ev[r["limit_step"]] if r["limit_step"] else ev[min(L, len(ev) - 1)]
            for g, v in r["groups"].items(): a.plot(ev[:len(v["disp"])], v["disp"], color=COL[g], label=g, lw=1.6)
            a.plot(ev[:len(r["miss_mm"])], r["miss_mm"], "k--", lw=1, label="dragged joint misses mouse")
            a.axvline(Lr, color="grey", lw=0.8); a.set_xlim(max(0, Lr - 10), Lr + 75); a.set_ylim(0, 450)
            a.set_title("%s: pops %d, miss at end %.0f mm, slip %.2f mm" % (title, r["pops"], r["miss_end"], r["slip_max"]), fontsize=9)
            b = ax[1][c]
            dk = [max(ev[i + 1] - ev[i], 1) for i in range(len(ev) - 1)]
            for k, v in r["watch"].items(): b.plot(ev[1:len(v["step"]) + 1], [x / d for x, d in zip(v["step"], dk)], lw=1.2, label=k)
            b.axhline(10, color="grey", lw=0.6, ls=":"); b.axvline(Lr, color="grey", lw=0.8); b.set_ylim(0, 60); b.set_xlabel("mouse travel (10 mm per event); grey = limit reached")
        ax[0][0].set_ylabel("moved from the press (mm)"); ax[1][0].set_ylabel("mm per 10 mm of mouse"); ax[0][2].legend(fontsize=7, loc="upper left"); ax[1][2].legend(fontsize=7, loc="upper left")
        fig.suptitle("%s, %s rig" % (nm, rg), fontsize=11); fig.tight_layout(); fig.savefig("pictures/rk_%s_%s.png" % (rg, nm), dpi=72); plt.close(fig)
print("done")
