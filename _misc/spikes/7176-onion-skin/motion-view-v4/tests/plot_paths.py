"""matplotlib pictures of the cached path data (system python). python plot_paths.py"""
import os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
V1 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PIC = os.path.join(V1, "pictures")
D = np.load(os.path.join(PIC, "path_data.npz"))
BG = "#2f2f33"
RAMP = np.array([[0.20, 0.35, 1.00], [0.10, 0.85, 0.95], [1.00, 0.90, 0.20], [1.00, 0.25, 0.10]])
GREEN = np.array([[0.30, 0.85, 0.45], [0.85, 0.90, 0.25], [1.00, 0.55, 0.15], [1.00, 0.10, 0.10]])
def ramp(t, stops):
    t = np.clip(t, 0, 1) * (len(stops) - 1); i = np.minimum(t.astype(int), len(stops) - 2); f = (t - i)[:, None]
    return stops[i] * (1 - f) + stops[i + 1] * f
def draw(ax, pos, speed, keys, axes, title, stops=RAMP, scale=None, ticks=True):
    p = pos[:, list(axes)]
    s = scale or np.percentile(speed, 95)
    col = ramp(speed / s, stops)
    seg = np.stack([p[:-1], p[1:]], 1)
    lc = LineCollection(seg, colors=col[:-1], linewidths=3); ax.add_collection(lc)
    if ticks:
        tg = np.gradient(p, axis=0); n = np.stack([-tg[:, 1], tg[:, 0]], 1); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        ext = max(np.ptp(p[:, 0]), np.ptp(p[:, 1]))
        for q, nn_ in zip(p, n):
            ax.plot([q[0] - nn_[0] * ext * 0.012, q[0] + nn_[0] * ext * 0.012], [q[1] - nn_[1] * ext * 0.012, q[1] + nn_[1] * ext * 0.012], color="#cccccc", lw=0.6)
    ax.scatter(p[~keys, 0], p[~keys, 1], c=col[~keys], s=8, zorder=3)
    ax.scatter(p[keys, 0], p[keys, 1], c=col[keys], s=48, marker="s", edgecolors="white", linewidths=0.8, zorder=4)
    ax.set_title(title, color="white", fontsize=10); ax.set_facecolor(BG); ax.set_aspect("auto"); ax.autoscale()
    ax.tick_params(colors="#aaaaaa", labelsize=7)
    for sp in ax.spines.values(): sp.set_color("#555555")
fig, axs = plt.subplots(2, 3, figsize=(15, 9), facecolor=BG)
draw(axs[0, 0], D["hand_pos"], D["hand_speed"], D["hand_key"], (1, 2), "Left hand tip (side view, Y-Z): slow at the ends, fast in the middle")
draw(axs[0, 1], D["hips_pos"], D["hips_speed"], D["hips_key"], (1, 2), "Hips (side view): the bob; points = frames, squares = keys")
draw(axs[0, 2], D["ball_pos"], D["ball_speed"], D["ball_key"], (1, 2), "Bouncing ball (side view): fast near the floor, slow at the top")
draw(axs[1, 0], D["cam_pos"], D["cam_speed"], D["cam_key"], (0, 1), "Camera (top view, X-Y)")
draw(axs[1, 1], D["foot_pos"], D["foot_speed"], D["foot_key"], (1, 2), "Left foot (side view)")
ax = axs[1, 2]; ax.set_facecolor(BG)
for k, c in (("hand", "#59a5ff"), ("hips", "#ffd24d"), ("ball", "#ff7a45"), ("foot", "#7bd88f")):
    ax.plot(D[k + "_frames"], D[k + "_speed"] * 100, color=c, label=k)
ax.set_title("Speed, cm per frame (what the colours encode)", color="white", fontsize=10); ax.legend(facecolor=BG, labelcolor="white", fontsize=8)
ax.tick_params(colors="#aaaaaa", labelsize=7)
for sp in ax.spines.values(): sp.set_color("#555555")
fig.suptitle("Motion View: paths from the pose cache, coloured by speed (slow = blue, fast = red)", color="white")
fig.tight_layout(); fig.savefig(os.path.join(PIC, "plot_paths_speed.png"), dpi=110, facecolor=BG); plt.close(fig)
# evenness / pop
fig, axs = plt.subplots(1, 3, figsize=(15, 4.6), facecolor=BG)
for ax, k, title in ((axs[0], "ball", "Ball, clean: smooth parabolas read green"), (axs[1], "ball_pop", "Ball with one key pushed 18 cm: the pop is red")):
    draw(ax, D[k + "_pos"], D[k + "_jitter"], D[k + "_key"], (1, 2), title, stops=GREEN, scale=np.percentile(D["ball_jitter"], 95) * 2.5)
ax = axs[2]; ax.set_facecolor(BG)
ax.plot(D["ball_frames"], D["ball_jitter"] * 100, color="#59d08a", label="clean"); ax.plot(D["ball_pop_frames"], D["ball_pop_jitter"] * 100, color="#ff5544", label="with pop")
ax.set_title("Evenness (second difference), cm per frame squared", color="white", fontsize=10); ax.legend(facecolor=BG, labelcolor="white"); ax.tick_params(colors="#aaaaaa", labelsize=7)
for sp in ax.spines.values(): sp.set_color("#555555")
fig.tight_layout(); fig.savefig(os.path.join(PIC, "plot_path_evenness_pop.png"), dpi=110, facecolor=BG); plt.close(fig)
# drag before / after
fig, axs = plt.subplots(1, 3, figsize=(15, 4.8), facecolor=BG)
for ax, k, title, axes in ((axs[0], "drag_hips", "Hips head, key at 25 dragged up 12 cm (location)", (1, 2)), (axs[1], "drag_handaim", "Hand tip, key at 25 aimed (rotate the hand bone about its head)", (1, 2)), (axs[2], "drag_hand2", "Hand tip, 2-bone aim (upper arm + forearm), same key", (1, 2))):
    b, a_, t, f = D[k + "_before"][:, list(axes)], D[k + "_after"][:, list(axes)], D[k + "_target"][list(axes)], int(D[k + "_frame"][0])
    ax.plot(b[:, 0], b[:, 1], "-o", color="#8899aa", ms=3, lw=1.5, label="before"); ax.plot(a_[:, 0], a_[:, 1], "-o", color="#ffb347", ms=3, lw=1.5, label="after the drag")
    ax.scatter([b[f - 1, 0]], [b[f - 1, 1]], c="white", s=70, marker="s", zorder=5, label="dragged key"); ax.scatter([t[0]], [t[1]], c="#ff4466", s=110, marker="x", zorder=6, label="mouse target")
    ax.set_title(title, color="white", fontsize=9); ax.set_facecolor(BG); ax.set_aspect("auto"); ax.legend(facecolor=BG, labelcolor="white", fontsize=7); ax.tick_params(colors="#aaaaaa", labelsize=7)
    for sp in ax.spines.values(): sp.set_color("#555555")
fig.tight_layout(); fig.savefig(os.path.join(PIC, "plot_drag_before_after.png"), dpi=110, facecolor=BG); plt.close(fig)
print("plots written")
