"""Collects the numbers of PUPPET_REPORT_V4_1.md from the result files of this run. Writes results/SUMMARY_V3_V4_V41.json and prints it."""
import json, os
V = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4_1/results")
J = lambda p: json.load(open(os.path.join(V, p)))
VS = ("v3", "v4", "v4_1"); out = {}
out["touchkeys"] = {v: J("%s_touchkeys/touchkeys_touchkeys.json" % v) for v in VS}
out["dragkeys"] = {v: J("%s_dragkeys/dragkeys_dragkeys.json" % v) for v in VS}
out["repeat"] = {v: J("%s_repeat/repeat_repeat.json" % v) for v in VS}
out["touch"] = {v: J("%s_touch/touch_rig_touch.json" % v) for v in VS + ("v4_1L",) if os.path.exists(os.path.join(V, "%s_touch/touch_rig_touch.json" % v))}
out["pinned"] = {v: J("%s_pinned/pinned_rig_pinned.json" % v) for v in VS + ("v4_1L",) if os.path.exists(os.path.join(V, "%s_pinned/pinned_rig_pinned.json" % v))}
t = out["touchkeys"]
for kind in ("euler", "quat", "axis"):
    for v in VS:
        rows = [r for r in t[v]["rows"] if r["kind"] == kind]
        print("touchkeys", kind, v, "key frames: mesh max %.3f | between keys: mesh max %.3f, channel change max %.2e, new curves max %d, keys added max %d, existing key change max %.2e" % (
            max(r["mesh_mm_max_over_frames"] for r in rows if r["at_key"]), max(r["mesh_mm_max_over_frames"] for r in rows if not r["at_key"]),
            max(r["channel_change_max"] for r in rows), max(r["new_curves_max"] for r in rows), max(r["keys_added_max"] for r in rows), max(r["existing_key_change_max"] for r in rows)))
for v in VS: print("touchkeys", v, "worst %.4f mm, rows over 1 mm %d of %d" % (t[v]["worst_mesh_mm"], t[v]["rows_over_1mm"], t[v]["n_rows"]))
d = out["dragkeys"]
for kind in ("euler", "quat", "axis"):
    for v in VS:
        rows = [r for r in d[v]["rows"] if r["kind"] == kind]
        print("dragkeys", kind, v, "largest turn between frames: before %.1f deg, after worst %.1f deg" % (max(r["step_deg_before"] for r in rows), max(r["step_deg_after"] for r in rows)))
for v in VS:
    print("repeat", v, {(r["kind"], r["interp"]): tuple(round(r["after"][n]["mesh_mm_max_over_frames"], 4) for n in ("1", "10", "50")) for r in out["repeat"][v]["rows"]})
for v, d_ in out["touch"].items():
    g = d_["groups"]; print("touch", v, d_["n_starts"], "worst %.4f ctl move %.4f turn %.4f >1mm %d; hyperext %.4f; keyed_past180 %.4f" % (d_["worst_mesh_mm"], d_["worst_control_move_mm"], d_["worst_control_turn_deg"], sum(1 for r in d_["rows"] if r["worst_mesh_mm"] > 1), g["hyperext"]["worst_mesh_mm"], g["keyed_past180"]["worst_mesh_mm"]))
for v, d_ in out["pinned"].items():
    hy = [r for r in d_["rows"] if r["group"] == "hyperext"]
    print("pinned", v, {r_: (round(d_[r_]["pinned_first_joint_moved_mm_max"], 2), round(d_[r_]["dragged_miss_mm_max"], 2)) for r_ in ("hand", "hips")},
          "hyperext hips drag: pinned %.1f miss %.1f; hand drag: pinned %.1f miss %.1f" % tuple(max(r[k] for r in hy if r["role"] == ro) for ro in ("hips", "hand") for k in ("pinned_first_joint_moved_mm_max", "dragged_joint_miss_mm")),
          "rows pinned>1mm", sum(1 for r in d_["rows"] if r["pinned_first_joint_moved_mm_max"] > 1))
json.dump({k: v for k, v in out.items() if k not in ("pinned", "touch")}, open(os.path.join(V, "SUMMARY_V3_V4_V41.json"), "w"), indent=1, default=str)
