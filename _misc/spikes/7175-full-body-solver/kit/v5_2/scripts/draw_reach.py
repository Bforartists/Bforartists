"""miss vs distance beyond limb reach (fresh drags) and the slow sweep, both rigs, puppet v5.1"""
import json, io, os
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from PIL import Image
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_1/review/")
C = {"plain": "#257de0", "rigify": "#f47230"}; NAME = {"plain": "plain biped", "rigify": "Rigify"}
fig, ax = plt.subplots(1, 3, figsize=(16, 5.2), dpi=100)
pop = {k: json.load(open(RV + "out/w3/rv51_%s_reachpic.json" % k))["reachpic"] for k in C}
for k in C:
    d = json.load(open(RV + "out/w1/rv51_%s_reach.json" % k)); r = [x for x in d["reach"] if x["pins"] == "nothing pinned"][0]
    x = [p["delta_mm"] for p in r["fresh"]]; y = [p["miss_before_release_mm"] for p in r["fresh"]]
    ax[0].plot(x, y, "-o", color=C[k], lw=2, ms=4, label=NAME[k])
    s = r["sweep"]; ax[1].plot(s["target_mm"], s["hand_mm"], color=C[k], lw=2, label=NAME[k])
    ax[2].plot(s["target_mm"], s["miss"], color=C[k], lw=2, label=NAME[k])
ax[1].plot([-60, 100], [-60, 100], color="#9c9c9c", lw=1, ls="--", label="hand on target")
for a in ax:
    a.axvline(0, color="#bbbbbb", lw=1); a.grid(color="#eeeeee"); a.spines[["top", "right"]].set_visible(False)
    a.set_xlabel("target beyond straight-arm reach (mm)")
for i, a in enumerate(ax): a.legend(frameon=False, fontsize=9, loc=("upper right", "upper left", "center right")[i])
ax[0].set_title("Fresh drag to each target (30 moves), miss at the end", fontsize=10.5); ax[0].set_ylabel("hand short of target (mm)")
ax[1].set_title("One slow drag outward, 0.5 mm per move: hand vs target", fontsize=10.5); ax[1].set_ylabel("hand beyond straight-arm reach (mm)")
ax[2].set_title("Same slow drag: miss (every 4th move; worst 4.3 plain, 6.1 Rigify)", fontsize=10.5); ax[2].set_ylabel("hand short of target (mm)")
ax[2].text(0.98, 0.95, "at the reach limit one 0.5 mm mouse step moves\nthe shoulder %.0f mm / %.0f deg (plain),\nthe forearm %.0f mm / %.0f deg (Rigify)" % (pop["plain"]["jump_mm"], pop["plain"]["deg"], pop["rigify"]["jump_mm"], pop["rigify"]["deg"]),
           transform=ax[2].transAxes, ha="right", va="top", fontsize=9)
fig.suptitle("The price: hand just beyond arm reach, nothing pinned (identical with hips or feet pinned), puppet v5.1", fontsize=12, fontweight="bold")
fig.tight_layout(rect=(0, 0, 1, 0.94))
buf = io.BytesIO(); fig.savefig(buf, format="png"); im = Image.open(buf).convert("RGB").quantize(colors=64); p = RV + "pictures/rv51_2_reach_price.png"; im.save(p, optimize=True); print(p, os.path.getsize(p) // 1024, "KB")
