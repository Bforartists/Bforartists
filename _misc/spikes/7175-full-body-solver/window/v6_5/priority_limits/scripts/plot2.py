# RV63 (item 2): movement of every body group against the mouse, per design (measured numbers, headless pull harness rp63.py)
import json, sys, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
CF = [("base", "v6.2 / v6.3 OFF"), ("b63", "builder's design ON"), ("e3", "review: body slides late + far parts held"), ("g6", "review: far parts held (static)")]
COL = dict(hips="#d62728", spine="#ff7f0e", chest="#bcbd22", neckhead="#2ca02c", shoulders="#17becf", arms="#1f77b4", legs="#9467bd")
def one(rg, nm, fn):
    fig, ax = plt.subplots(1, len(CF), figsize=(17, 4.2), sharey=True)
    for a, (lab, title) in zip(ax, CF):
        r = next(x for x in json.load(open("out/%s/r_%s_v53_%s.json" % (lab, rg, rg)))["pulls2"] if x["name"] == nm); L = r["limit_step"] or 0
        for g, v in r["groups"].items(): a.plot(range(len(v["disp"])), v["disp"], color=COL[g], label=g, lw=1.6)
        a.plot(range(len(r["miss_mm"])), r["miss_mm"], "k--", lw=1, label="dragged joint misses the mouse by")
        a.axvline(L, color="grey", lw=0.8); a.set_xlim(max(0, L - 15), min(r["steps"], L + 60)); a.set_ylim(0, 250)
        a.set_title("%s\nhead step max %.0f mm, pops %d" % (title, r["watch"]["HeadTop"]["step_max"], r["pops"]), fontsize=9); a.set_xlabel("mouse step (10 mm each); grey = limit reached")
    ax[0].set_ylabel("moved from the press (mm)"); ax[-1].legend(fontsize=7, loc="upper left")
    fig.suptitle("%s, %s rig: how far each body part has moved (measured, headless)" % (nm, rg), fontsize=11); fig.tight_layout(); fig.savefig(fn, dpi=110); print(fn)
one("rigify", "thigh_out_free", "pictures/rv63_item2_thigh_out_free_rigify.png")
one("plain", "uarm_back", "pictures/rv63_item2_uarm_back_plain.png")
one("rigify", "elbow_fwd", "pictures/rv63_item2_elbow_fwd_rigify.png")
