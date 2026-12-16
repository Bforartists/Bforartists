import numpy as np, matplotlib, json
matplotlib.use("Agg"); import matplotlib.pyplot as plt
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/face_bendy_probe/")
z = np.load(W + "out/face_auto/joints.npz", allow_pickle=True); P = z["P"]; par = z["parent"]; names = list(z["names"])
fig, axs = plt.subplots(1, 2, figsize=(13, 7))
for ax, lim in zip(axs, (None, (-0.3, 0.3, 1.55, 2.0))):
    for i, p in enumerate(par):
        if p >= 0: ax.plot([P[i][0], P[p][0]], [P[i][2], P[p][2]], "-", color="#1f77b4", lw=0.8)
    roots = [i for i, p in enumerate(par) if p < 0]; ax.scatter(P[roots][:, 0], P[roots][:, 2], s=14, c="#d62728", zorder=3)
    ax.set_aspect("equal"); ax.grid(alpha=0.2)
    if lim: ax.set_xlim(lim[0], lim[1]); ax.set_ylim(lim[2], lim[3])
axs[0].set_title("automatic map of the generated Rigify rig: %d joints, %d separate roots (red dots)" % (len(par), sum(1 for p in par if p < 0)), fontsize=10)
axs[1].set_title("zoom on the head: every face bone is its own one-bone tree", fontsize=10)
fig.tight_layout(); fig.savefig(W + "pictures/face2_automap_forest.png", dpi=75)
# speed vs joints
T = json.load(open(W + "out/speed_table.json"))
rows = [("single bone", *T["single"]), ("bendy tail", *T["tail"]), ("bendy arm\n(Stretch To)", *T["arm"]), ("bendy arm\n(free)", *T["arm_free"]), ("CloudRig biped\n(hand map)", *T["cloud"]), ("Rigify human+face\n(hand map)", *T["face_hand"]), ("Rigify human+face\n(automap)", *T["face_auto"])]
fig, ax = plt.subplots(figsize=(9, 4.2)); x = np.arange(len(rows)); ax.bar(x, [r[2] for r in rows], color="#1f77b4"); ax.errorbar(x, [r[2] for r in rows], yerr=[[0] * len(rows), [r[4] - r[2] for r in rows]], fmt="none", ecolor="#d62728", capsize=4)
ax.set_xticks(x); ax.set_xticklabels(["%s\n%d joints" % (r[0], r[1]) for r in rows], fontsize=7); ax.set_ylabel("ms per drag step (median; red = worst)"); ax.set_yscale("log"); ax.grid(alpha=0.2, axis="y")
ax.set_title("Cost of one drag step per rig (headless, log scale)", fontsize=10); fig.tight_layout(); fig.savefig(W + "pictures/speed_vs_joints.png", dpi=75)
