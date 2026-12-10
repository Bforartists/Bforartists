"""v5.7 review: draw 'chest twist by skin grab' (system python + matplotlib) from a_pic_*.json: front and top views, before (grey) / after (blue), chest section tinted by weight, grab point and mouse target."""
import json, sys, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
OUT = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_7/review")
runs = [("a_pic_a_pic_plain_v57", "plain biped, v5.7 as delivered"), ("a_pic_a_pic_plain_patch", "plain biped, review patch"), ("a_pic_a_pic_rigify", "Rigify biped, v5.7")]
fig, axs = plt.subplots(2, 3, figsize=(15, 10))
for c, (tag, title) in enumerate(runs):
    d = json.load(open("%s/out/%s.json" % (OUT, tag))); X0, X1 = np.array(d["X0"]), np.array(d["X1"]); T = np.array(d["tri"]); w = np.array(d["w"]); up, fwd, lat = map(np.array, (d["up"], d["fwd"], d["lat"]))
    P0, P1 = np.array(d["P0"]), np.array(d["P1"]); par = d["parent"]; hit = np.array(d["hit"]); tgt = np.array(d["target"])
    for r, (ax2, name) in enumerate((((lat, up), "front"), ((lat, fwd), "top"))):
        ax = axs[r, c]; a, b = ax2
        def pr(X): X = np.atleast_2d(X); return np.stack([X @ -a, X @ b], 1) if name == "front" else np.stack([X @ -a, X @ b], 1)
        Xs = X0 if name == "front" else X0
        for X, fc, al in ((X0, (0.6, 0.6, 0.6), 0.25), (X1, (0.35, 0.55, 0.9), 0.35)):
            Y = pr(X); polys = Y[T]; cols = np.tile(np.array(fc + (al,)), (len(T), 1))
            if X is X1: wt = w[T].mean(1); cols[:, :3] = np.where(wt[:, None] > 0.05, np.array([1.0, 0.55, 0.0]) * wt[:, None] + np.array(fc) * (1 - wt[:, None]), cols[:, :3]); cols[:, 3] = np.where(wt > 0.05, 0.75, al)
            ax.add_collection(PolyCollection(polys, facecolors=cols, edgecolors="none"))
        for P, col in ((P0, "0.3"), (P1, "navy")):
            Y = pr(P)
            for j, p in enumerate(par):
                if p >= 0: ax.plot([Y[p, 0], Y[j, 0]], [Y[p, 1], Y[j, 1]], color=col, lw=1.2)
        h = pr(hit)[0]; t = pr(tgt)[0]; ax.plot(*h, "o", color="red"); ax.annotate("", xy=t, xytext=h, arrowprops=dict(arrowstyle="->", color="red", lw=2))
        ax.set_aspect("equal"); ax.autoscale(); ax.set_xticks([]); ax.set_yticks([])
        if name == "top": ax.set_ylim(pr(X0)[:, 1].min() - 0.15, pr(X0)[:, 1].max() + 0.15)
        ax.set_title("%s - %s view\npress: %s, twist spine/spine1/chest %s deg" % (title, name, d["plan"], "/".join(str(d["twist"][k]) for k in ("spine", "spine1", "chest"))) if r == 0 else "%s - top view (looking down)" % title, fontsize=9)
fig.suptitle("Chest skin grab pulled 150 mm sideways (red arrow), feet pinned. Grey = before, blue = after, orange = chest section (tint by weight).\nPlain as delivered: the press is a neck drag (lean, no twist). With the review patch and on Rigify: the chest turns (twist).", fontsize=11)
plt.tight_layout(); plt.savefig(OUT + "/pictures/a_chest_twist_by_skin_grab.png", dpi=90); print("ok")
