"""Reviewer: a grid of end poses (rows x columns) from caps npz files, one view, using the drawing helpers of drawr_q.py (copy of the tester's drawq.py, v5_3 drawr style).
usage: python gridq.py <picture name> <title> <view> <row spec> [<row spec> ...]
row spec: "<row label>=<npz>@<key>|<col title>;<npz>@<key>|<col title>;..."   key = task_route (Q01_A) or reach_R1_oracle ..."""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
import drawr_q as D

name, title, view = sys.argv[1:4]; rows = []
for spec in sys.argv[4:]:
    lab, cells = spec.split("=", 1); rows.append((lab, [c.split("|") for c in cells.split(";")]))
nr = len(rows); nc = max(len(c) for _, c in rows)
fig = plt.figure(figsize=(3.6 * nc + 0.6, 2.7 * nr + 0.7), dpi=100); fig.suptitle(title, fontsize=10.5, fontweight="bold", y=0.997)
for r, (lab, cells) in enumerate(rows):
    for c, cell in enumerate(cells):
        ref, ct = cell[0], cell[1]; zm = cell[2] if len(cell) > 2 else None  # zoom: "<joint>:<radius m>"
        npz, key = ref.split("@", 1); z = np.load(npz); F = z["FACES"]; par = z["parent"]; names = [str(x) for x in z["names"]]; ix = {n: i for i, n in enumerate(names)}
        X0 = z[key + "|X0"].astype(float); X1 = z[key + "|X1"].astype(float); P1 = z[key + "|P1"].astype(float); tgt = z[key + "|target"].astype(float)
        h = 0.92 / nr; ax = fig.add_axes([0.04 + c * 0.96 / nc, 0.02 + (nr - 1 - r) * h, 0.96 / nc - 0.006, h - 0.05]); ax.set_aspect("equal"); ax.axis("off")
        D.mesh(ax, X0, F, view, D.GHOST, 1, shade=False); D.mesh(ax, X1, F, view, D.SOLID, 2)
        xy = D.proj(P1, view); ax.add_collection(LineCollection([[xy[par[k]], xy[k]] for k in range(len(par)) if par[k] >= 0], colors="#1b2838", linewidths=0.5, zorder=3))
        p = D.proj(tgt[None], view)[0]; ax.plot([p[0]], [p[1]], marker="x", color="#d4a017", ms=9, mew=2.2, zorder=6)
        pts = np.concatenate([D.proj(X0, view), D.proj(X1, view), p[None]]); lo, hi = pts.min(0), pts.max(0); pad = 0.05 * (hi - lo).max()
        ax.set_xlim(lo[0] - pad, hi[0] + pad); ax.set_ylim(lo[1] - pad, hi[1] + pad)
        if zm:
            jn, rad = zm.split(":"); q = D.proj(P1[ix[jn]][None], view)[0]; rad = float(rad); ax.set_xlim(q[0] - rad, q[0] + rad); ax.set_ylim(q[1] - rad, q[1] + rad)
            ax.scatter(xy[:, 0], xy[:, 1], s=6, c="#1b2838", zorder=4)
        ax.set_title(ct, fontsize=8, fontweight="bold")
        if c == 0: fig.text(0.005, 0.02 + (nr - 1 - r) * h + h / 2, lab, rotation=90, va="center", fontsize=9, fontweight="bold")
D.save(fig, name)
