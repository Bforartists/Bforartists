"""matplotlib pictures made from real data of the add-on (pictures/v2_data.npz, written by t20_plot_data.py). Colours are the theme colours the add-on draws with."""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
V = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PIC = os.path.join(V, "pictures")
D = np.load(os.path.join(PIC, "v2_data.npz"))
BG = "#2f2f33"
def proj(*arrs):
    allp = np.concatenate([np.asarray(a).reshape(-1, 3) for a in arrs]); span = np.ptp(allp, axis=0); ax = list(np.argsort(-span)[:2]); return ax
def setup(ax, title):
    ax.set_facecolor(BG); ax.set_aspect("equal"); ax.set_title(title, color="white", fontsize=9)
    ax.tick_params(colors="#999", labelsize=6)
    for s in ax.spines.values(): s.set_color("#555")
def fig_():
    f = plt.figure(figsize=(5.2, 3.6), dpi=100); f.patch.set_facecolor(BG); return f
def dot(ax, p, c, s, edge=None): ax.scatter(p[:, 0], p[:, 1], s=s, c=[c], edgecolors=edge or "none", linewidths=0.8, zorder=5)
col = lambda n: tuple(D[n])
# (1) a path with key points and tangent handles in the theme colours
a = proj(D["p1_path"], D["p1_L"], D["p1_R"]); P = D["p1_path"][:, a]
f = fig_(); ax = f.add_subplot(111); setup(ax, "Path with key points and tangent handles (theme colours, keys selected)")
ax.plot(P[:, 0], P[:, 1], color="#d0d0d8", lw=1.6, zorder=1)
ax.scatter(P[:, 0], P[:, 1], s=6, c="#d0d0d8", zorder=2)
for i in range(len(D["p1_F"])):
    k = D["p1_K"][i][a]
    for side in ("L", "R"):
        h = D["p1_" + side][i][a]
        ax.plot([k[0], h[0]], [k[1], h[1]], color=col("colsel_AUTO_CLAMPED"), lw=1.4, zorder=3)
        dot(ax, h[None], col("col_handle_dot"), 22, edge="#eeeeee")
dot(ax, D["p1_K"][:, a], col("col_key_sel"), 44, edge="#eeeeee")
f.savefig(os.path.join(PIC, "v2_1_path_handles.png"), facecolor=BG, bbox_inches="tight"); plt.close(f)
# (3) handle drag before / after
a = proj(D["p3_before"], D["p3_after"], D["p3_R0"], D["p3_R1"], D["p3_L1"])
f = fig_(); ax = f.add_subplot(111); setup(ax, "Handle drag on the Ball's bounce: the arc bends, key and times stay")
B, A_ = D["p3_before"][:, a], D["p3_after"][:, a]
ax.plot(B[:, 0], B[:, 1], color="#888", lw=1.4, ls="--", label="before", zorder=1)
ax.plot(A_[:, 0], A_[:, 1], color="#e8e8f0", lw=1.8, label="after", zorder=2)
k = D["p3_key"][a]
for s, c in (("0", "colsel_FREE"), ("1", "colsel_ALIGNED")):
    for side in ("L", "R"):
        h = D["p3_%s%s" % (side, s)][a]
        ax.plot([k[0], h[0]], [k[1], h[1]], color=col(c), lw=1.4, zorder=3, alpha=0.5 if s == "0" else 1.0)
        dot(ax, h[None], col("col_primary") if (s == "1" and side == "R") else col("col_handle_dot"), 26 if s == "1" else 14, edge="#eeeeee")
dot(ax, k[None], col("col_key_sel"), 50, edge="#eeeeee")
ax.legend(facecolor=BG, labelcolor="white", fontsize=7, loc="upper right")
f.savefig(os.path.join(PIC, "v2_3_handle_drag.png"), facecolor=BG, bbox_inches="tight"); plt.close(f)
# (2) spacing slip before / after
a = proj(D["p2_poly"]); poly = D["p2_poly"][:, a]
f = fig_(); ax = f.add_subplot(111); setup(ax, "Slip spacing: same curve, the frame dots move along it")
ax.plot(poly[:, 0], poly[:, 1], color="#999", lw=1.4, zorder=1)
b = D["p2_before"][:, a]; af = D["p2_after"][:, a]
ax.scatter(b[:, 0], b[:, 1], s=36, facecolors="none", edgecolors="#aaa", linewidths=1.0, zorder=3, label="before")
ax.scatter(af[:, 0], af[:, 1], s=20, c=[col("col_secondary")], zorder=4, label="after")
ax.scatter(af[[0, -1], 0], af[[0, -1], 1], s=44, c=[col("col_key")], edgecolors="#eeeeee", zorder=5)
fd = int(D["p2_fd"][0]); i = fd - int(D["p2_frames"][0])
ax.annotate("frame %d" % fd, af[i], xytext=(8, 8), textcoords="offset points", color="white", fontsize=7)
ax.legend(facecolor=BG, labelcolor="white", fontsize=7)
f.savefig(os.path.join(PIC, "v2_2_spacing_slip.png"), facecolor=BG, bbox_inches="tight"); plt.close(f)
# (4) slide along the path
a = proj(D["p4_poly"]); poly = D["p4_poly"][:, a]
f = fig_(); ax = f.add_subplot(111); setup(ax, "Slide along the path: the key keeps its frame, the pose moves on the old arc")
ax.plot(poly[:, 0], poly[:, 1], color="#999", lw=1.4, ls="--", zorder=1, label="old path")
ax.plot(D["p4_after"][:, a[0]], D["p4_after"][:, a[1]], color="#e8e8f0", lw=1.6, zorder=2, label="new path")
fi = int(D["p4_key"][0]) - int(D["p4_frames"][0])
dot(ax, D["p4_before"][fi][a][None], col("col_key"), 40, edge="#eeeeee")
dot(ax, D["p4_after"][fi][a][None], col("col_primary"), 50, edge="#eeeeee")
ax.annotate("key before", D["p4_before"][fi][a], xytext=(-40, -14), textcoords="offset points", color="white", fontsize=7)
ax.annotate("key after (on the old path)", D["p4_after"][fi][a], xytext=(6, 8), textcoords="offset points", color="white", fontsize=7)
ax.legend(facecolor=BG, labelcolor="white", fontsize=7)
f.savefig(os.path.join(PIC, "v2_4_slide.png"), facecolor=BG, bbox_inches="tight"); plt.close(f)
print("pictures written")
