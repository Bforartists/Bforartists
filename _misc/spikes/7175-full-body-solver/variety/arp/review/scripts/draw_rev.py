"""REVIEW: picture sheets from the caps npz files of rvw_rev.py (evaluated rig mesh). Drawing code from v5_3/scripts/drawr.py (imported, output folder redirected).
ghost = reference (named per panel), solid = pose, red = where the pose differs from the ghost by more than 30 mm, red dots = pinned joints, yellow x = mouse target,
dark lines = puppet joints. usage: python draw_rev.py <sheet>[,<sheet>]"""
import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_3/scripts"))
import numpy as np
import drawr as D
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
V = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/arp/review/")
D.PIC = V + "pictures/"; os.makedirs(D.PIC, exist_ok=True)
_Z = {}


def Z(test, tag=None):
    p = V + "results/%s/caps_arp_v53_%s.npz" % (test, tag or test)
    if p not in _Z: _Z[p] = np.load(p)
    return _Z[p]


def col(test, key, head, cap, hot=True, tag=None, tgt=True):
    z = Z(test, tag); g = lambda f: z[key + "|" + f].astype(float) if key + "|" + f in z.files else None
    pins = [int(x) for x in z[key + "|pins"]] if key + "|pins" in z.files else []
    return dict(F=z["FACES"], par=z["parent"], X0=g("X0"), X1=g("X1"), P1=g("P1"), tgt=(g("target") if tgt else None), head=head, cap=cap, pins=[p for p in pins if p >= 0],
                Xcmp=(g("X0") if hot else None), hot_mm=30.0)


def panel(fig, x, w, c, views, lim):
    F = c["F"]; hot = None
    if c.get("Xcmp") is not None: hot = (np.linalg.norm(c["X1"] - c["Xcmp"], axis=1)[F].max(1) * 1e3 > c.get("hot_mm", 30.0))
    for r, view in enumerate(views):
        h = 0.78 / len(views)
        ax = fig.add_axes([x, 0.16 + (len(views) - 1 - r) * (h + 0.005), w - 0.006, h]); ax.set_aspect("equal"); ax.axis("off")
        if c.get("X0") is not None: D.mesh(ax, c["X0"], F, view, D.GHOST, 1, shade=False)
        D.mesh(ax, c["X1"], F, view, D.SOLID, 2, hot=hot)
        if c.get("P1") is not None:
            xy = D.proj(c["P1"], view); par = c["par"]; ax.add_collection(LineCollection([[xy[par[k]], xy[k]] for k in range(1, len(par)) if par[k] >= 0], colors="#1b2838", linewidths=0.6, zorder=3))
            for j in c["pins"]: ax.plot([xy[j, 0]], [xy[j, 1]], "o", color="#d62020", ms=7, mec="white", mew=0.8, zorder=5)
        if c.get("tgt") is not None: q = D.proj(c["tgt"][None], view)[0]; ax.plot([q[0]], [q[1]], marker="x", color="#d4a017", ms=9, mew=2.2, zorder=4)
        lo, hi = lim[view]; ax.set_xlim(lo[0], hi[0]); ax.set_ylim(lo[1], hi[1])
        if r == 0: ax.set_title(c["head"], fontsize=9.5, fontweight="bold")
        ax.text(0.99, 0.01, view, transform=ax.transAxes, ha="right", va="bottom", fontsize=7, color="gray")
    fig.text(x + 0.003, 0.15, c.get("cap", ""), fontsize=7.6, family="monospace", va="top")


def sheet(name, title, cols, foot, views=("front", "side")):
    n = len(cols); fig = plt.figure(figsize=(16, 10.5), dpi=100); fig.suptitle(title, fontsize=12.5, fontweight="bold", y=0.99)
    lim = D.limits([dict(X0=c["X0"], X1=c["X1"], tgt=c["tgt"]) for c in cols], views)
    for i, c in enumerate(cols): panel(fig, 0.005 + i * (0.99 / n), 0.99 / n, c, views, lim)
    fig.text(0.5, 0.006, foot, ha="center", fontsize=8.5); D.save(fig, name)


FOOT = "red = >30 mm from the ghost, red dots = pins, yellow x = mouse target, dark lines = solver joints. ARP light biped, evaluated rig mesh."
if __name__ == "__main__":
    which = sys.argv[1].split(",")
    exec(open(V + "scripts/draw_rev_sheets.py", encoding="utf-8").read())
