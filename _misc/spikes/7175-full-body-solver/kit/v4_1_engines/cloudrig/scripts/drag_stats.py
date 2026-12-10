"""Own script: per map, version and role: statistics of the real drags of d_drags.py (28 starts x 4 roles). Writes results/DRAG_STATS.json."""
import json, statistics as st
out = {}
for m in ("T", "LIKOR", "LIKO"):
    for v in ("v3", "v4_1"):
        d = json.load(open("results/dd_%s_%s/d_drags_%s_%s.json" % (v, m, v, m)))["drag"]
        for role in ("hand", "hips", "chest", "foot"):
            r = [x for x in d if x["role"] == role]
            isik = lambda x: "IK spine" in x["start"] or "stored" in x["start"]
            g = lambda rows, k: (round(max(x[k] for x in rows), 2) if rows else None)
            wm = max(r, key=lambda x: x["rig_miss_mm"]); wp = max(r, key=lambda x: x["pinned_all_joints_moved_mm"])
            out["%s|%s|%s" % (m, v, role)] = dict(n_starts=len(r), miss_median_mm=round(st.median(x["rig_miss_mm"] for x in r), 2), miss_max_mm=g(r, "rig_miss_mm"), worst_miss_start=wm["start"],
                                                  miss_max_spine_FK_starts_mm=g([x for x in r if not isik(x)], "rig_miss_mm"), miss_max_spine_stored_IK_starts_mm=g([x for x in r if isik(x)], "rig_miss_mm"),
                                                  pinned_moved_max_mm=g(r, "pinned_all_joints_moved_mm"), worst_pinned_start=wp["start"], puppet_miss_max_mm=g(r, "puppet_miss_mm"))
json.dump(out, open("results/DRAG_STATS.json", "w"), indent=1)
for k, v in out.items(): print(k, v)
