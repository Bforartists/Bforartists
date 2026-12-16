"""REVIEW: one picture: how far each face drag ends from the mouse, head pinned (PIN location + rotation), three maps. Plain python + matplotlib."""
import json, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
O = (__import__("os").environ.get("PUPPET_WORK", ".") + "/face_bendy_probe/review/out/")
runs = [("builder's map", "sl_face_orig.json", "#9a9a9a"), ("corrected map (works today)", "sl_face_fix.json", "#3d7dd8"), ("corrected map + location write (prototype)", "sl_face_fixloc.json", "#e08a1e")]
cases = [("jaw_open_tangent", "jaw open\n(chin down+back)"), ("tongue_tip_up", "tongue tip\nup 10 mm"), ("lip_corner_up", "lip corner\nup 10 mm"), ("brow_inner_up", "inner brow\nup 12 mm"), ("ear_out20", "ear tip\nout 20 mm"), ("eye_side10", "eye look\nside 10 mm")]
asked = {}
fig, ax = plt.subplots(figsize=(10, 4.6), dpi=130)
w = 0.26; x = np.arange(len(cases))
for k, (lab, f, col) in enumerate(runs):
    d = json.load(open(O + f)); v = [d[c + "@head"]["miss_mm"] for c, _ in cases]
    for c, _ in cases: asked[c] = d[c + "@head"]["asked_mm"]
    b = ax.bar(x + (k - 1) * w, v, w, label=lab, color=col)
    for xi, vi in zip(x + (k - 1) * w, v): ax.text(xi, vi + 1, "%.1f" % vi, ha="center", va="bottom", fontsize=7)
ax.set_xticks(x); ax.set_xticklabels(["%s\n(asked %.0f mm)" % (t, asked[c]) for c, t in cases], fontsize=8)
ax.set_ylabel("ends this far from the mouse (mm)"); ax.set_title("Face drags on the generated Rigify human, head pinned (location + rotation), window solver settings", fontsize=9)
ax.legend(fontsize=8, frameon=False); ax.spines[["top", "right"]].set_visible(False); ax.set_ylim(0, 48)
ax.text(0.99, 0.62, "what stays for jaw, ear and eye: the point moves on a circle around its pivot,\na straight-line target is partly off that circle. Builder's tongue tip = the throat end", transform=ax.transAxes, ha="right", va="top", fontsize=7, color="#555")
plt.tight_layout(); plt.savefig((__import__("os").environ.get("PUPPET_WORK", ".") + "/face_bendy_probe/review/pictures/face_head_pinned_three_maps.png")); print("ok")
