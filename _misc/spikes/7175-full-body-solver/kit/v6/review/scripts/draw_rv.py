"""REVIEW v6: the three pictures of the review (pop mechanism, waist bend, twist by grab), from review/out. python draw_rv.py"""
import json, glob, os
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v6/review"); O = RV + "/out"; PIC = RV + "/pictures"; os.makedirs(PIC, exist_ok=True)
RIGS = ["rigify", "arp", "mixamo", "cloudrig", "rigcreator"]
C = {"v5.3": "#7f7f7f", "v6": "#d62728", "v6 + hinge stops only": "#ff9896", "v6 + patch (stops)": "#2ca02c", "v6 + patch (stops, per component)": "#98df8a"}


def inreach(lb, rg):
    f = glob.glob("%s/%s/r_%s_*.json" % (O, lb, rg))
    if not f: return None
    r = json.load(open(f[0])); return sum(1 for t in r["tasks"] for d in t["drags"] for p in d["pops_all"] if p["where"] == "in reach")


# ---------------- 1: pop mechanism
fig = plt.figure(figsize=(13, 8.2))
for k, (mode, title) in enumerate([("bud", "budgeted (simulated clock, 1.15 ms per iteration)"), ("full", "unbudgeted (every step solved to the end)")]):
    ax = fig.add_subplot(2, 2, k + 1)
    runs = [("v5.3", mode + "_v53"), ("v6", mode + "_v6"), ("v6 + hinge stops only", mode + "_pH"), ("v6 + patch (stops)", mode + "_pS"), ("v6 + patch (stops, per component)", mode + "_pC")]
    w = 0.16
    for i, (lab, lb) in enumerate(runs):
        v = [inreach(lb, rg) or 0 for rg in RIGS]
        ax.bar(np.arange(len(RIGS)) + (i - 2) * w, v, w, label=lab, color=C[lab])
    ax.set_xticks(range(len(RIGS))); ax.set_xticklabels(RIGS); ax.set_ylabel("in-reach pops, T01-T17 (84 drags)"); ax.set_title("In-reach pops, deterministic, " + title, fontsize=9)
    if k == 0: ax.legend(fontsize=7, loc="upper left")
# T07A0 crouch frames, Rigify
ax = fig.add_subplot(2, 2, 3)
for lab, lb, col in [("v5.3", "pic_v53", C["v5.3"]), ("v6", "pic_v6", C["v6"]), ("v6 + patch", "pic_patch", C["v6 + patch (stops)"])]:
    z = np.load(glob.glob("%s/%s/raw_rigify_*.npz" % (O, lb))[0]); key = "T07|A|0"
    ax.plot(z[key + "##jump"], color=col, label=lab, lw=1.5)
ax.set_xlim(20, 60); ax.set_xlabel("frame"); ax.set_ylabel("largest joint move in the frame (mm)"); ax.legend(fontsize=8)
ax.set_title("Rigify T07 crouch (hips down, feet pinned): v6 stalls one frame (0.0 mm),\nthen jumps 126 mm when the ankle rule's soft cost lets go; hard stops: smooth", fontsize=9)
# T09B1 wrist
ax = fig.add_subplot(2, 2, 4)
for lab, lb, col in [("v5.3", "pic_v53", C["v5.3"]), ("v6", "pic_v6", C["v6"]), ("v6 + patch", "pic_patch", C["v6 + patch (stops)"])]:
    z = np.load(glob.glob("%s/%s/raw_rigify_*.npz" % (O, lb))[0]); key = "T09|A|3"
    ax.plot(z[key + "##deg"], color=col, label=lab, lw=1.2)
ax.axhline(4.0, color="k", ls=":", lw=0.8); ax.text(1, 4.4, "pop rule: > 4 deg per frame", fontsize=7)
ax.set_xlabel("frame"); ax.set_ylabel("largest joint turn in the frame (deg)"); ax.legend(fontsize=8)
ax.set_title("Rigify T09 drag 4 (elbow pinned, hand placed): with the soft cost the wrist\nslides along its limit 5-8 deg every frame (14 pops); hard stops: 2", fontsize=9)
fig.tight_layout(); fig.savefig(PIC + "/r6_1_pop_mechanism.png", dpi=72); plt.close(fig)

# ---------------- 2: waist bend
def trunk(rg, k):
    f = "%s/trunk/%s_%s.json" % (O, rg, k)
    return json.load(open(f))["rows"] if os.path.exists(f) else {}
fig, axs = plt.subplots(1, 3, figsize=(14, 4.6))
J = ["Spine", "Spine1", "Spine2", "Neck", "Head"]
for ax, (case, ttl) in zip(axs, [("W1_chest_fwd100_hips", "chest pulled 100 mm forward, hips pinned:\nforward bend per joint (deg, + = forward)"),
                                 ("W3_chest_fwddown150_feet", "chest pulled forward-down 150 mm, feet pinned:\nforward bend per joint (deg)"),
                                 ("W7_bow_head_fwd350_down300_feet", "bow: head 350 forward / 300 down, feet pinned:\nforward bend per joint (deg)")]):
    runs = [("v5.3", "v53"), ("v6", "v6"), ("v6 + patch", "patch"), ("v6 bow option", "v6bow")]
    for i, (lab, k) in enumerate(runs):
        for jr, rg in enumerate(["rigify", "mixamo"]):
            r = trunk(rg, k).get(case)
            if not r: continue
            v = [-r["bend_fwd_share"].get(s, 0.0) for s in J]
            ax.bar(np.arange(len(J)) + (i * 2 + jr - 3.5) * 0.1, v, 0.1, color=["#7f7f7f", "#d62728", "#2ca02c", "#1f77b4"][i], alpha=(1.0 if jr == 0 else 0.55), label=("%s (%s)" % (lab, rg)))
    ax.axhline(0, color="k", lw=0.6); ax.set_xticks(range(len(J))); ax.set_xticklabels(J); ax.set_title(ttl, fontsize=9)
    r6 = trunk("rigify", "v6").get(case, {}); r3 = trunk("rigify", "v53").get(case, {})
    ax.text(0.02, 0.02, "Rigify chest moved: v5.3 %s mm, v6 %s mm; head %s / %s mm" % (r3.get("Spine2_moved_mm"), r6.get("Spine2_moved_mm"), r3.get("HeadTop_moved_mm"), r6.get("HeadTop_moved_mm")), transform=ax.transAxes, fontsize=7)
axs[0].legend(fontsize=6, ncol=2)
fig.tight_layout(); fig.savefig(PIC + "/r6_2_waist_bend.png", dpi=72); plt.close(fig)

# ---------------- 3: twist by grab
fig, axs = plt.subplots(1, 2, figsize=(14, 4.8))
cases = [("G4_chest_skin_arc40_hips", "skin point turned on a 40 deg arc, hips pinned"), ("G5_chest_skin_arc40_feet", "arc, feet pinned"), ("G1_chest_skin_side150_hips", "skin point pulled straight sideways 150 mm, hips pinned"),
         ("G2_chest_skin_side150_feet", "straight sideways, feet pinned"), ("G3_chest_DOT_side150_hips", "chest DOT sideways 150, hips pinned"), ("G6_shoulder_back120_hips", "shoulder back 120, hips pinned")]
rg_l = ["plain", "rigify", "arp", "mixamo", "cloudrig"]
for ax, key, lab in [(axs[0], "twist", "chest twist reached (deg, about the vertical)"), (axs[1], "side", "sum of side bend of the spine joints (deg)")]:
    for i, rg in enumerate(rg_l):
        rows = trunk(rg, "v6"); v = []
        for c, _ in cases:
            r = rows.get(c, {})
            if not r: v.append(0); continue
            v.append(abs(r["twist_world"].get("Spine2", 0.0)) if key == "twist" else sum(abs(x) for s, x in r["bend_side_share"].items() if s.startswith("Spine")))
        ax.bar(np.arange(len(cases)) + (i - 2) * 0.16, v, 0.16, label=rg)
    ax.set_xticks(range(len(cases))); ax.set_xticklabels([c[1] for c in cases], rotation=18, ha="right", fontsize=7); ax.set_ylabel(lab, fontsize=8)
axs[0].legend(fontsize=7); axs[0].set_title("v6 grab point: the arc path twists (36-40 deg); a straight sideways pull with the hips pinned\nleans the torso 52-60 deg instead on the control rigs (head 520-670 mm, hands 680-840 mm)", fontsize=9)
axs[1].set_title("side bend: the same pull, hips vs feet pinned, gives a lean or a twist", fontsize=9)
fig.tight_layout(); fig.savefig(PIC + "/r6_3_twist_by_grab.png", dpi=72); plt.close(fig)
print("pictures written", sorted(os.listdir(PIC)))
