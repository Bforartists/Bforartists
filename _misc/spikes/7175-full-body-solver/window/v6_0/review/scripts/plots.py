"""REVIEW v6.0: the pictures (plain python + matplotlib, reads review/out). python plots.py"""
import json, os, glob
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/review"); O = RV + "/out"; PIC = RV + "/pictures"; os.makedirs(PIC, exist_ok=True)
C1, C2 = "#c0392b", "#2471a3"
# 1. the layer outside its contacts (biped steps): visible vs the animator's own keys, per frame
a = json.load(open(O + "/tail/tail_steps.json")); b = json.load(open(O + "/final_tail/tail_steps.json"))
fig, ax = plt.subplots(figsize=(8, 3.6))
ax.plot([r[0] for r in a["per_frame"]], [r[2] for r in a["per_frame"]], color=C1, lw=2, label="v6.0 as delivered")
ax.plot([r[0] for r in b["per_frame"]], [r[2] for r in b["per_frame"]], color=C2, lw=2, label="with the review patch (scene made again)")
for name, s, e in a["contacts"]: ax.axvspan(s, (e or 33) - 1, color="0.85", alpha=0.35, lw=0)
ax.axvline(21.5, color="0.4", ls=":", lw=1); ax.text(22, ax.get_ylim()[1] * 0.9, "no contact after frame 21", fontsize=8, color="0.3")
ax.set_xlabel("frame"); ax.set_ylabel("layer effect, mm\n(shown pose vs your own keys)"); ax.set_title("Biped steps: what the hidden layer changes, per frame (grey = contact frames)", fontsize=10)
ax.legend(fontsize=8, frameon=False); fig.tight_layout(); fig.savefig(PIC + "/rv60_1_layer_outside_contacts.png", dpi=120); plt.close(fig)
# 2. key poses after removing every contact, vs what the animator saw
rows = []
for lab, fo, fp in (("biped steps scene", O + "/promise/promise_steps.json", O + "/final_promise/promise_steps.json"), ("tentacle wall scene", O + "/promise/promise_tentacle.json", O + "/final_promise/promise_tentacle.json")):
    rows.append((lab, max(json.load(open(fo))["key_poses_after_removal_vs_seen_mm"].values()), max(json.load(open(fp))["key_poses_after_removal_vs_seen_mm"].values())))
for s in ("row", "overlap", "first", "root", "rot", "unpin"):
    fo = O + "/blind/blind_plain_%s.json" % s; fp = O + "/final_blind/blind_plain_%s.json" % s
    if os.path.exists(fo) and os.path.exists(fp):
        rows.append(("blind: " + s, max(json.load(open(fo))["removal"]["key_poses_vs_seen_mm"].values()), max(json.load(open(fp))["removal"]["key_poses_vs_seen_mm"].values())))
fig, ax = plt.subplots(figsize=(8, 3.8)); y = range(len(rows))
ax.barh([i + 0.2 for i in y], [r[1] for r in rows], 0.4, color=C1, label="v6.0 as delivered"); ax.barh([i - 0.2 for i in y], [r[2] for r in rows], 0.4, color=C2, label="with the review patch")
ax.set_yticks(list(y)); ax.set_yticklabels([r[0] for r in rows], fontsize=8); ax.invert_yaxis(); ax.set_xlabel("largest change of a key pose, mm")
ax.set_title("After removing every contact: key poses against what you saw", fontsize=10); ax.legend(fontsize=8, frameon=False); fig.tight_layout(); fig.savefig(PIC + "/rv60_2_keyposes_after_removal.png", dpi=120); plt.close(fig)
# 3. speed: seconds until the window answers after one pose
sp = {}
for f in glob.glob(O + "/final_speed/*.json"):
    d = json.load(open(f)); sp[d["scenario"]] = d
fig, ax = plt.subplots(figsize=(8, 3.6)); i = 0; labels = []
deliv = {"steps": [3.67, 3.92], "tent": [1.32, 1.15], "row": [32.1, 38.6]}   # delivered code: promise.py (steps / tentacle pose inside and outside), blind row (P at 3, pose at 6)
for sc in ("tent", "steps", "row"):
    if sc not in sp: continue
    acts = [a for a in sp[sc]["actions"] if a.get("cache")]
    ax.bar(i, max(deliv[sc]), 0.35, color=C1); ax.bar(i + 0.4, max(a["return_s"] for a in acts), 0.35, color=C2)
    ax.bar(i + 0.8, max(a["slices_total_s"] for a in acts), 0.35, color="#7fb3d5"); labels.append((i + 0.4, {"tent": "tentacle wall", "steps": "biped steps", "row": "plain biped,\nopen contact"}[sc])); i += 1.6
ax.set_xticks([l[0] for l in labels]); ax.set_xticklabels([l[1] for l in labels], fontsize=8); ax.set_yscale("log"); ax.set_ylabel("seconds (log)")
from matplotlib.patches import Patch
ax.legend(handles=[Patch(color=C1, label="v6.0: frozen until done (worst action)"), Patch(color=C2, label="patch: until the window answers (worst)"), Patch(color="#7fb3d5", label="patch: rest finished by the timer (worst total)")], fontsize=8, frameon=False)
ax.set_title("Write-down after one pose or one switch", fontsize=10); fig.tight_layout(); fig.savefig(PIC + "/rv60_3_writedown_seconds.png", dpi=120); plt.close(fig)
# 4. badges that can be clicked
b0 = json.load(open(O + "/badge/badge_plain.json")); b1 = json.load(open(O + "/final_badge/badge_plain_grace.json"))
fig, ax = plt.subplots(figsize=(8, 3.2)); keys = [(r["yaw"], r["scale"], r["joint"]) for r in b0["rows"]]
ax.bar(range(len(keys)), [r["works"] for r in b0["rows"]], 0.4, color=C1, label="v6.0"); ax.bar([k + 0.4 for k in range(len(keys))], [r["works"] for r in b1["rows"]], 0.4, color=C2, label="patch")
ax.set_xticks([k + 0.2 for k in range(len(keys))]); ax.set_xticklabels(["%s\n%.0f deg x%.1f" % (j, y, s) for y, s, j in keys], fontsize=6, rotation=90); ax.set_ylabel("badges that can be clicked (of 5)")
ax.set_title("Click badges reachable with the mouse (hover rule replayed, plain biped)", fontsize=10); ax.legend(fontsize=8, frameon=False); fig.tight_layout(); fig.savefig(PIC + "/rv60_4_badges.png", dpi=120); plt.close(fig)
print("pictures written")
