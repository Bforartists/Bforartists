import numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/face_bendy_probe/")
z = np.load(W + "out/face_hand/pic_face_hand.npz", allow_pickle=True); names = list(z["names"]); e = z["edges"]
cases = [("jaw_open", "jaw_tip", "side", "jaw tip dragged 10 mm back / 30 mm down"), ("tongue_tip_out", "tongue_tip", "side", "tongue tip dragged 20 mm forward"), ("lip_corner_L_out", "lip_L_tip", "front", "lip corner dragged 20 mm out"),
         ("brow_L_up", "brow_L_tip", "front", "brow end dragged 15 mm up"), ("eye_L_aim", "eye_L_tip", "front", "eye aim point dragged 30 mm sideways"), ("head_tip_side", "head_end", "front", "head top dragged 80 mm sideways (the body case)")]
fig, axs = plt.subplots(2, 3, figsize=(15, 9))
for ax, (c, jn, view, title) in zip(axs.ravel(), cases):
    ax_i = (0, 2) if view == "front" else (1, 2)
    for key, col, lw in (("ev0", "#9aa0a6", 0.3), ("ev1", "#1f77b4", 0.4)):
        P = z[c + "__" + key]; ax.add_collection(LineCollection(P[e][:, :, ax_i], colors=col, linewidths=lw, alpha=0.8))
    P0 = z[c + "__P0"]; P1 = z[c + "__P1"]; sel = [i for i, n in enumerate(names) if not n.startswith(("hips", "spine", "thigh", "shin", "foot", "toe", "clav", "uarm", "farm", "hand", "neck"))]
    ax.scatter(P0[sel][:, ax_i[0]], P0[sel][:, ax_i[1]], s=5, c="#555555"); ax.scatter(P1[sel][:, ax_i[0]], P1[sel][:, ax_i[1]], s=7, c="#d62728")
    j = names.index(jn); t = z[c + "__target"]; ax.plot(t[ax_i[0]], t[ax_i[1]], "x", color="#e6b800", ms=14, mew=3); ax.plot(P1[j][ax_i[0]], P1[j][ax_i[1]], "o", mfc="none", mec="#e6b800", ms=12, mew=2)
    ax.set_aspect("equal"); ax.autoscale(); ax.set_title(title + " (%s view)" % view, fontsize=10); ax.grid(alpha=0.2)
fig.suptitle("Rigify human face, hand-written control map: grey = start, blue = end head mesh; grey dots = joints at start, red dots = joints at end; yellow x = mouse target, yellow ring = where the dragged joint ended", fontsize=10)
fig.tight_layout(rect=(0, 0, 1, 0.95)); fig.savefig(W + "pictures/face1_hand_map_drags.png", dpi=75)
