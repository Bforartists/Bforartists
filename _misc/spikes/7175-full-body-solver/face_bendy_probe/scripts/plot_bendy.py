"""system python + matplotlib: before/after pictures of the bendy tests from out/bendy_*/pic_*.npz"""
import numpy as np, sys, json, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/face_bendy_probe/")
def load(w): return np.load(W + "out/bendy_%s/pic_%s.npz" % (w, w), allow_pickle=True)
def panel(ax, z, case, title, xlim=None, zlim=None):
    e = z["edges"]; g = lambda k: z[case + "__" + k]
    for key, col, lw, al in (("ev0", "#9aa0a6", 0.35, 0.7), ("ev1", "#1f77b4", 0.45, 0.9)):
        P = g(key); ax.add_collection(LineCollection(P[e][:, :, [0, 2]], colors=col, linewidths=lw, alpha=al))
    for key, col in (("b0", "#555555"), ("b1", "#d62728")):
        B = g(key); ax.add_collection(LineCollection(B[:, :, [0, 2]], colors=col, linewidths=1.6 if key == "b1" else 1.0, alpha=0.9, linestyles="-" if key == "b1" else "--"))
    t = g("target"); ax.plot(t[0], t[2], marker="x", color="#e6b800", ms=12, mew=3)
    pins = g("pins")
    for p in np.atleast_2d(pins):
        if p.size == 3: ax.plot(p[0], p[2], marker="o", mfc="none", mec="#d62728", ms=11, mew=2)
    ax.set_aspect("equal"); ax.set_title(title, fontsize=9); ax.autoscale(); ax.margins(0.08)
    ax.grid(alpha=0.2); ax.set_xlabel("x (m)", fontsize=7); ax.set_ylabel("z (m)", fontsize=7); ax.tick_params(labelsize=6)
def sheet(w, cases, fname, suptitle):
    z = load(w); n = len(cases); cols = 2 if n > 1 else 1; rows = (n + cols - 1) // cols
    fig, axs = plt.subplots(rows, cols, figsize=(6.2 * cols, 3.6 * rows), squeeze=False)
    for ax in axs.ravel(): ax.axis("off")
    for ax, (c, t) in zip(axs.ravel(), cases): ax.axis("on"); panel(ax, z, c, t)
    fig.suptitle(suptitle + "\ngrey = start, blue = end mesh; dashed = straight bones at start, red = straight bones at end; yellow x = mouse target; red ring = pin", fontsize=9)
    fig.tight_layout(rect=(0, 0, 1, 0.94)); fig.savefig(W + "pictures/" + fname, dpi=80); plt.close(fig)
if __name__ == "__main__":
    sheet("single", [("tip_up_300", "tip dragged up/in 300 mm"), ("tip_sideways_300", "tip dragged toward the camera"), ("skin_mid_up_200", "skin point mid-bone dragged up 200 mm"), ("skin_mid_up_300_pinroot", "same, root pinned (pin is released: root is the dragged section)")], "bendy1_single_bone.png", "Single bendy bone, 16 segments, shape = pose curve/ease values (front view, x-z)")
    sheet("tail", [("tip_up_500_rootpin", "tip up, root pinned"), ("tip_curl_in_rootpin", "tip curled back, root pinned"), ("mid_t03_up_rootpin", "middle joint t03 up, root pinned"), ("tip_up_pin_t03", "tip up, t03 pinned"), ("skin_t02mid_rootpin", "skin mid bone 2 dragged, root pinned"), ("skin_t04mid_rootpin", "skin mid bone 4 dragged, root pinned")], "bendy2_tail.png", "Bendy tail: 5 bones x 10 segments, automatic handles")
    sheet("arm", [("fore_tip_up_200", "wrist (fore.tip) up 224 mm: nothing moves"), ("upper_tip_up_100", "elbow (upper.tip) up: only the head of the bone moves"), ("skin_upper_mid_up_150", "skin mid upper arm"), ("skin_fore_mid_up_150", "skin mid forearm: nothing moves")], "bendy3_arm_stretchto.png", "Bendy arm with tangent handles and Stretch To (as riggers build it)")
    sheet("arm_free", [("fore_tip_up_200", "wrist up (no Stretch To)"), ("fore_tip_up_200_pinupper", "wrist up, shoulder pinned"), ("skin_fore_mid_up_150", "skin mid forearm"), ("skin_upper_mid_up_150", "skin mid upper arm (root bone: whole arm moves)")], "bendy4_arm_free_handles.png", "Bendy arm with tangent handles, no Stretch To")
