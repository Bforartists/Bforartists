"""One sheet comparing the same task under the three maps (what went wrong without limits). usage: python drawq_cmp.py"""
import sys; sys.dont_write_bytecode = True
import numpy as np
import drawq as D
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
O = D.W + "out/"
cols = [("auto/caps_auto_v53_tasks.npz", "Q12_B", "AUTO map (no limits), Q12 hind paw to belly"), ("c1/caps_plain_v53_tasks.npz", "Q12_B", "structure map c1 (no limits), Q12"), ("plain/caps_plain_v53_tasks.npz", "Q12_B", "final map (hinges+limits), Q12"),
        ("auto/caps_auto_v53_tasks.npz", "Q13_A", "AUTO map, Q13 hind paw back/up"), ("c1/caps_plain_v53_tasks.npz", "Q13_B", "c1 map, Q13 (route B)"), ("plain/caps_plain_v53_tasks.npz", "Q13_B", "final map, Q13 (route B)")]
n = len(cols); fig = plt.figure(figsize=(3.9 * n, 5.0), dpi=100); fig.suptitle("What went wrong without joint limits: the hind leg folds the wrong way (hock / stifle flip). Same drag, three maps. ghost = start, solid = end", fontsize=11, fontweight="bold", y=0.995)
for c, (f, key, lab) in enumerate(cols):
    z = np.load(O + f); F = z["FACES"]; par = z["parent"]
    X0 = z[key + "|X0"].astype(float); X1 = z[key + "|X1"].astype(float); P1 = z[key + "|P1"].astype(float); tgt = z[key + "|target"].astype(float)
    ax = fig.add_axes([c / n + 0.004, 0.03, 1 / n - 0.008, 0.82]); ax.set_aspect("equal"); ax.axis("off")
    D.mesh(ax, X0, F, "side", D.GHOST, 1, shade=False); D.mesh(ax, X1, F, "side", D.SOLID, 2)
    xy = D.proj(P1, "side"); ax.add_collection(LineCollection([[xy[par[k]], xy[k]] for k in range(len(par)) if par[k] >= 0], colors="#1b2838", linewidths=0.5, zorder=3))
    p = D.proj(tgt[None], "side")[0]; ax.plot([p[0]], [p[1]], marker="x", color="#d4a017", ms=9, mew=2.2, zorder=6)
    # zoom on the hind half
    ax.set_xlim(-0.52, -0.05); ax.set_ylim(-0.01, 0.72)
    names = [str(x) for x in z["names"]]
    for nm in ("hth_L", "hknee_L", "hhock_L", "hpaw_L", "DEF-thigh.L", "DEF-shin.L", "DEF-foot.L", "DEF-toe.L"):
        if nm in names: q = D.proj(P1[names.index(nm)][None], "side")[0]; ax.plot([q[0]], [q[1]], "o", color="#c0392b", ms=4, zorder=7)
    ax.set_title(lab, fontsize=8.5, fontweight="bold")
D.save(fig, "went_wrong_hind_leg_flip.png")
