# K1: k_plot.py <off label> <new label> [pull ...]  one PNG per rig and pull in pictures/: how far each body group has moved from the press (left: OFF, right: new) and the per-step movement of head / free hand / free foot (bottom)
import json, sys, os, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
COL = dict(hips="#d62728", spine="#ff7f0e", chest="#bcbd22", neckhead="#2ca02c", shoulders="#17becf", arms="#1f77b4", legs="#9467bd")
off, new = sys.argv[1], sys.argv[2]; only = set(a for a in sys.argv[3:])
os.makedirs("pictures", exist_ok=True)
for rg in ("plain", "rigify"):
    D = {l: {r["name"]: r for r in json.load(open("out/%s/r_%s_v53_%s.json" % (l, rg, rg)))["pulls2"]} for l in (off, new)}
    for nm in D[off]:
        if only and nm not in only: continue
        fig, ax = plt.subplots(2, 2, figsize=(13, 7.2), sharex="col")
        L = D[off][nm]["limit_step"] or D[new][nm]["limit_step"] or 0
        for c, (lab, title) in enumerate(((off, "OFF (today)"), (new, "priority levels ON"))):
            r = D[lab][nm]; Lr = r["limit_step"] or L; a = ax[0][c]
            for g, v in r["groups"].items(): a.plot(range(len(v["disp"])), v["disp"], color=COL[g], label=g, lw=1.6)
            a.plot(range(len(r["miss_mm"])), r["miss_mm"], "k--", lw=1, label="dragged joint misses mouse")
            a.axvline(Lr, color="grey", lw=0.8); a.set_xlim(max(0, Lr - 10), min(r["steps"], Lr + 70)); a.set_ylim(0, 450 if c == 0 else 450)
            a.set_title("%s: pops %d, miss at end %.0f mm" % (title, r["pops"], r["miss_end"]), fontsize=9)
            b = ax[1][c]
            for k, v in r["watch"].items(): b.plot(range(1, len(v["step"]) + 1), v["step"], lw=1.2, label=k)
            b.axhline(10, color="grey", lw=0.6, ls=":"); b.axvline(Lr, color="grey", lw=0.8); b.set_ylim(0, 60); b.set_xlabel("mouse step (10 mm each); grey = limit reached")
        ax[0][0].set_ylabel("moved from the press (mm)"); ax[1][0].set_ylabel("per mouse step (mm)"); ax[0][1].legend(fontsize=7, loc="upper left"); ax[1][1].legend(fontsize=7, loc="upper left")
        fig.suptitle("%s, %s rig" % (nm, rg), fontsize=11); fig.tight_layout(); fig.savefig("pictures/k_%s_%s.png" % (rg, nm), dpi=80); plt.close(fig)
print("done")
