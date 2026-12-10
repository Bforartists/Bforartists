import json, re
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_2")
d = json.load(open(W + "/tests/out/ta/ta.json")); FR = list(range(1, 61))
bd = d["a_tip_dist_mm"]
fig, ax = plt.subplots(figsize=(9, 4)); ax.axvspan(15, 40, color="#ffe9b0", label="contact 15-40")
ax.plot(FR, [bd["before"][str(f)] for f in FR], "o-", color="#c0392b", ms=3, label="animation as keyed (no cache)"); ax.plot(FR, [max(bd["after"][str(f)], 1e-3) for f in FR], "s-", color="#1f77b4", ms=3, label="with the cache (contact kept up to date)")
ax.set_yscale("log"); ax.set_xlabel("frame"); ax.set_ylabel("tip distance from the plant (mm, log)"); ax.axhline(1.0, color="gray", ls=":"); ax.text(1, 1.15, "1 mm target", color="gray", fontsize=8); ax.legend(fontsize=8); ax.set_title("Tentacle wall: tip distance to the plant per frame"); fig.tight_layout(); fig.savefig(W + "/pictures/tip_distance_to_plant.png", dpi=130)
st = d["a_tip_step_all"]
fig, ax = plt.subplots(figsize=(9, 4)); ax.axvspan(15, 40, color="#ffe9b0")
ax.plot([f for f in FR[1:]], [st[str(f)]["before"] for f in FR[1:]], "o-", color="#c0392b", ms=3, label="animation as keyed"); ax.plot([f for f in FR[1:]], [st[str(f)]["after"] for f in FR[1:]], "s-", color="#1f77b4", ms=3, label="with the cache")
ax.set_xlabel("frame"); ax.set_ylabel("tip travel from the previous frame (mm)"); ax.legend(fontsize=8); ax.set_title("Tip travel per frame (no pop in or out of the contact)"); fig.tight_layout(); fig.savefig(W + "/pictures/tip_travel_per_frame.png", dpi=130)
km = d["keymap"]; rows = sorted([k for k in km if "contact" not in k], key=lambda k: re.search(r'"(t\d+)"', k).group(1)) + [k for k in km if "contact" in k]
fig, ax = plt.subplots(figsize=(10, 4.6))
for i, k in enumerate(rows):
    for f, ty, v in km[k]:
        if "contact" in k: ax.scatter(f, i, marker="s", s=40, color="#2ca02c" if v > 0.5 else "#7f7f7f", zorder=3)
        elif ty == "GENERATED": ax.scatter(f, i, marker="D", s=8, color="#7f8fa6", zorder=2)
        else: ax.scatter(f, i, marker="D", s=46, color="#222", zorder=3)
ax.set_yticks(range(len(rows))); ax.set_yticklabels([re.search(r'"([^"]+)"', k).group(1) + (" contact" if "contact" in k else " rot.w") for k in rows], fontsize=7); ax.invert_yaxis(); ax.set_xlabel("frame")
ax.set_title("Dope Sheet-like key map: big diamond = your key, small diamond = contact in-between (GENERATED), square = contact key (green on, grey off)"); ax.title.set_fontsize(8); fig.tight_layout(); fig.savefig(W + "/pictures/keymap_dopesheet_like.png", dpi=130)
print("plots ok")
