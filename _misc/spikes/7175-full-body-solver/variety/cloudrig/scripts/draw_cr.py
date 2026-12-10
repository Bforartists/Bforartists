"""VAR pictures for the CloudRig round from caps_*.npz of rvw_cr.py (evaluated rig mesh). Mesh drawing from v5_3/scripts/drawr.py (imported). ghost = start pose, solid blue = end pose, dark lines = puppet (solver) joints,
yellow x = last mouse target, magenta circles = pinned joints, red faces = moved more than 30 mm against the compared pose (when a comparison is given).
usage: python draw_cr.py <sheet>[,<sheet>]"""
import sys, os, textwrap
sys.dont_write_bytecode = True
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_3/scripts"))
import numpy as np
import drawr as D
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
V = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/cloudrig/")
D.PIC = V + "pictures/"; os.makedirs(D.PIC, exist_ok=True)
TASKS = V + "results/tasks/"


def load(tag, kind="cloudrig"): return np.load(TASKS + "caps_%s_v53_%s.npz" % (kind, tag))


def cap(z, key, head, cap_txt, pins=(), cmp_key=None, zcmp=None):
    names = list(z["names"]); d = dict(F=z["FACES"], par=z["parent"], X0=z[key + "|X0"].astype(float), X1=z[key + "|X1"].astype(float), P1=z[key + "|P1"].astype(float), tgt=z[key + "|target"].astype(float),
                                      head=head, cap=textwrap.fill(cap_txt, 44), pins=[z[key + "|P1"][names.index(p)].astype(float) for p in pins if p in names])
    if cmp_key is not None: d["Xcmp"] = (zcmp or z)[cmp_key + "|X1"].astype(float)
    return d


def panel(fig, x, w, c, views, lim):
    D.panel(fig, x, w, c, views, lim)
    axs = fig.axes[-len(views):]
    for ax, view in zip(axs, views):
        for q in c.get("pins", []):
            xy = D.proj(q[None], view)[0]; ax.plot([xy[0]], [xy[1]], marker="o", mfc="none", mec="#c2185b", ms=9, mew=1.8, zorder=5)


def sheet(name, title, cols, foot, views=("front", "side"), size=(16, 10.5), shared=False):
    n = len(cols); fig = plt.figure(figsize=size, dpi=100); fig.suptitle(title, fontsize=12.5, fontweight="bold", y=0.99)
    for g in range(0, n, n if shared else 1):
        lim = D.limits(cols[g:g + (n if shared else 1)], views)
        for i in range(g, min(n, g + (n if shared else 1))): panel(fig, 0.005 + i * (0.99 / n), 0.99 / n, cols[i], views, lim)
    fig.text(0.5, 0.006, foot, ha="center", fontsize=8.5)
    D.save(fig, name)


def J(sheetname, st="fk_LIKOR"):
    pass


if __name__ == "__main__":
    which = sys.argv[1].split(",")
    exec(open(V + "scripts/draw_cr_sheets.py").read())
