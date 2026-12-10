"""V61: the three pictures. python draw61.py"""
import json, os
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v6_1"); T = RV + "/results/trunk"; PIC = RV + "/pictures"; os.makedirs(PIC, exist_ok=True)
RIGS = ["plain", "rigify", "arp", "mixamo", "cloudrig", "rigcreator"]
def rows(rg, lb):
    f = "%s/%s_%s.json" % (T, rg, lb); return json.load(open(f))["rows"] if os.path.exists(f) else {}
BEF, AFT = "#d62728", "#2ca02c"
# 1: twist by a straight sideways pull of the chest skin point (hips pinned / feet pinned)
fig, axs = plt.subplots(1, 4, figsize=(17, 4.6))
for ax, (case, ttl) in zip(axs[:2], [("s150h", "skin point 120 mm in front of the spine pulled straight sideways 150 mm, HIPS pinned"), ("s150f", "same pull, FEET pinned")]):
    x = np.arange(len(RIGS)); w = 0.2
    tw_b = [abs(rows(r, "base1").get(case, {}).get("twist_total_deg", 0)) for r in RIGS]; ln_b = [rows(r, "base1").get(case, {}).get("lean_total_deg", 0) for r in RIGS]
    tw_a = [abs(rows(r, "tw_final4").get(case, {}).get("twist_total_deg", 0)) for r in RIGS]; ln_a = [rows(r, "tw_final4").get(case, {}).get("lean_total_deg", 0) for r in RIGS]
    ax.bar(x - 1.5 * w, tw_b, w, color=BEF, alpha=0.5, label="twist, before (v6 + patch)"); ax.bar(x - 0.5 * w, ln_b, w, color=BEF, label="lean, before")
    ax.bar(x + 0.5 * w, tw_a, w, color=AFT, alpha=0.5, label="twist, v6.1"); ax.bar(x + 1.5 * w, ln_a, w, color=AFT, label="lean, v6.1")
    ax.set_xticks(x); ax.set_xticklabels(RIGS, fontsize=7); ax.set_ylabel("chest turn from the press (deg)"); ax.set_title(ttl, fontsize=8)
axs[0].legend(fontsize=6)
ax = axs[2]; x = np.arange(len(RIGS))
for i, (lb, col, lab) in enumerate([("base1", BEF, "before"), ("tw_final4", AFT, "v6.1")]):
    ax.bar(x + (i - 0.5) * 0.35, [rows(r, lb).get("s150h", {}).get("HeadTop_moved_mm", 0) for r in RIGS], 0.35, color=col, label=lab)
ax.set_xticks(x); ax.set_xticklabels(RIGS, fontsize=7); ax.set_ylabel("head top moved (mm)"); ax.set_title("head travel, hips pinned, 150 mm sideways pull", fontsize=8); ax.legend(fontsize=7)
ax = axs[3]
for i, (lb, col, lab) in enumerate([("base1", BEF, "before"), ("tw_final4", AFT, "v6.1")]):
    ax.bar(x + (i - 0.5) * 0.35, [rows(r, lb).get("s150h", {}).get("largest_sample_move_mm", 0) for r in RIGS], 0.35, color=col, label=lab)
ax.set_xticks(x); ax.set_xticklabels(RIGS, fontsize=7); ax.set_ylabel("largest single 5 mm sample move (mm)"); ax.set_title("largest joint move in one sample", fontsize=8)
fig.tight_layout(); fig.savefig(PIC + "/v61_1_twist_by_straight_pull.png", dpi=72); plt.close(fig)
# 2: hips dragged 100 mm forward with the chest pinned
fig, axs = plt.subplots(1, 2, figsize=(12, 4.4))
ax = axs[0]; x = np.arange(len(RIGS))
for i, (lb, col, lab) in enumerate([("wp", BEF, "v6 + patch"), ("wf3", AFT, "v6.1")]):
    ax.bar(x + (i - 0.5) * 0.35, [rows(r, lb).get("W5_hips_fwd100_chestpinned", {}).get("Hips_moved_mm", 0) for r in RIGS], 0.35, color=col, label=lab)
ax.axhline(100, color="k", ls=":", lw=0.8); ax.text(0, 102, "mouse: 100 mm", fontsize=7); ax.set_xticks(x); ax.set_xticklabels(RIGS, fontsize=7); ax.set_ylabel("hips moved (mm)"); ax.legend(fontsize=7)
ax.set_title("hips pulled 100 mm forward, chest pinned (position + orientation)", fontsize=8)
ax = axs[1]; J = ["Spine", "Spine1", "Spine2"]
for i, (lb, col, lab) in enumerate([("wp", BEF, "v6 + patch"), ("wf3", AFT, "v6.1")]):
    r = rows("rigify", lb).get("W5_hips_fwd100_chestpinned", {}); ax.bar(np.arange(3) + (i - 0.5) * 0.35, [-r.get("bend_fwd_share", {}).get(s, 0) for s in J], 0.35, color=col, label=lab)
ax.axhline(0, color="k", lw=0.6); ax.set_xticks(range(3)); ax.set_xticklabels(["spine1", "spine2", "spine3 (chest)"]); ax.set_ylabel("forward bend per spine joint (deg)"); ax.set_title("Rigify: the spine bends between the hips and the pinned chest (S, the chest orientation is pinned)", fontsize=8); ax.legend(fontsize=7)
fig.tight_layout(); fig.savefig(PIC + "/v61_2_hips_drag_chest_pinned.png", dpi=72); plt.close(fig)
# 3: waist bend share
fig, axs = plt.subplots(1, 3, figsize=(15, 4.4))
for ax, rg in zip(axs, ["rigify", "plain", "arp"]):
    for i, (lb, col, lab) in enumerate([("wp", BEF, "v6 + patch"), ("wf3", AFT, "v6.1")]):
        r = rows(rg, lb).get("W1_chest_fwd100_hips", {}); ax.bar(np.arange(3) + (i - 0.5) * 0.35, [-r.get("bend_fwd_share", {}).get(s, 0) for s in J], 0.35, color=col, label="%s (head moved %s mm)" % (lab, r.get("HeadTop_moved_mm")))
    ax.axhline(0, color="k", lw=0.6); ax.set_xticks(range(3)); ax.set_xticklabels(["spine1", "spine2", "spine3 (chest)"]); ax.set_ylabel("forward bend per joint (deg)"); ax.set_title("%s: chest pulled 100 mm forward, hips pinned" % rg, fontsize=8); ax.legend(fontsize=7)
fig.tight_layout(); fig.savefig(PIC + "/v61_3_waist_bend_share.png", dpi=72); plt.close(fig)
print(sorted(os.listdir(PIC)))
