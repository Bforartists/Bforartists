"""review v5.7 Feature B pictures from out/b_hold_traj_<rig>.json (plain python + matplotlib): (1) holder range-end jump, (2) bake before / after foot path."""
import json, os
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
R = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_7/review/")
os.makedirs(R + "pictures", exist_ok=True)
fig, axs = plt.subplots(1, 2, figsize=(13, 4.8))
for ax, rig, title in ((axs[0], "plain", "plain biped, both feet pinned 3-20, hips keyed 300 mm sideways"), (axs[1], "tube", "tentacle T12, tip pinned 3-20, base keyed 250 mm sideways")):
    T = json.load(open(R + "out/b_proto_traj_%s_all.json" % rig))   # one process, no bake removed before a measured run (b_proto.py order=anim,holders0,holders4,holders8,proto0)
    plant = np.array(T["anim"]["plant"])
    for lab, name, st in (("anim", "animation alone", dict(color="0.6", ls="--")), ("holders0", "holder, ramp 0", dict(color="#d62728")),
                          ("holders4", "holder, ramp 4", dict(color="#ff7f0e")), ("holders8", "holder, ramp 8", dict(color="#bcbd22")),
                          ("bake", "bake (puppet solve)", dict(color="#1f77b4", lw=2.5)), ("proto0", "reviewer prototype: FK keys at range ends + holder", dict(color="#2ca02c", ls=":", lw=2.5))):
        if lab not in T: continue
        pl = np.array(T[lab]["plant"] or plant); fr = sorted(int(f) for f in T[lab]["traj"]); d = [np.linalg.norm(np.array(T[lab]["traj"][str(f)]) - pl) * 1e3 for f in fr]
        ax.plot(fr, d, marker="o", ms=3, label=name, **st)
    ax.axvspan(3, 20, color="#e8f0ff", zorder=0); ax.axvline(20.5, color="k", lw=0.8)
    ax.text(20.7, ax.get_ylim()[1] * 0.92, "range ends", fontsize=8)
    ax.set_xlabel("frame"); ax.set_ylabel("distance of the pinned point from its plant (mm)"); ax.set_title(title, fontsize=9); ax.grid(alpha=0.3)
axs[0].legend(fontsize=7, loc="upper left")
fig.suptitle("Holder range-end jump: at the range end the holder lets go and the foot snaps back to where the FK animation has it (312 / 233 mm in one frame);\na ramp spreads it (62 mm per frame for ramp 4); FK keys solved at the range ends remove it (11.7 mm = the animation's own step)", fontsize=9)
fig.tight_layout(); fig.savefig(R + "pictures/b_holder_range_end_jump.png", dpi=130); plt.close(fig)

T = json.load(open(R + "out/b_hold_traj_plain.json")); plant = np.array(T["H1 animation alone_plant"])
fig, ax = plt.subplots(figsize=(7.5, 5.5))
for lab, name, st in (("H1 animation alone", "before bake (animation): foot slides", dict(color="#d62728")), ("H1 bake (puppet solve)", "after bake (step 1)", dict(color="#1f77b4", lw=2.5))):
    fr = sorted(int(f) for f in T[lab]); P = np.array([T[lab][str(f)] for f in fr]) * 1e3
    ax.plot(P[:, 0], P[:, 1], marker="o", ms=3, label=name, **st)
    for f, p in zip(fr, P):
        if f in (1, 3, 10, 20, 21, 24, 30): ax.annotate(str(f), p[:2], fontsize=7, xytext=(3, 3), textcoords="offset points")
ax.plot(plant[0] * 1e3, plant[1] * 1e3, "k*", ms=14, label="plant (pinned 3-20)")
ax.set_aspect("equal", adjustable="datalim"); ax.set_xlabel("x (mm, top view)"); ax.set_ylabel("y (mm)"); ax.grid(alpha=0.3); ax.legend(fontsize=8)
ax.set_title("Left foot path seen from above, frames 1-30 (numbers = frames)\nbake holds 0.02 mm on 3-20; after 20 the new leg curves keep the frame-20 pose (constant extrapolation),\nso frames 21-30 also differ from the animation (foot 12-28 mm from the plant instead of 312-330 mm)", fontsize=9)
fig.tight_layout(); fig.savefig(R + "pictures/b_bake_foot_path.png", dpi=130); plt.close(fig)
print("ok")
