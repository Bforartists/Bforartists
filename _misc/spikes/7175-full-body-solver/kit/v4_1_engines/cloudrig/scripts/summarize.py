"""Own script: collects the numbers of the report from the result files into results/SUMMARY.json and prints them. Run from the work folder."""
import json, os, glob
def L(p):
    return json.load(open(p)) if os.path.exists(p) else None
S = {}
KITS = {"v4_1_T": "kit_v4_1_T", "v4_1_LIKO": "kit_v4_1_LIKO", "v4_1_LIKOR": "kit_v4_1_LIKOR", "v3_T": "kit_v3_T", "v3_LIKO": "kit_v3_LIKO"}
for k, d in KITS.items():
    r = d + "/results/"; o = {}
    c = L(r + "check_map.json")
    if c: o["check_problems"] = len(c.get("problems", [])); o["check_stopped"] = bool(c.get("stopped"))
    t = L(r + "touch_rig_touch.json")
    if t:
        rows = t["rows"]
        o["touch"] = dict(n_starts=t["n_starts"], worst_mesh_mm=t["worst_mesh_mm"], starts_over_1mm=sum(1 for x in rows if x["worst_mesh_mm"] > 1.0), worst_control_move_mm=t["worst_control_move_mm"], worst_control_turn_deg=t["worst_control_turn_deg"],
                          groups={g: dict(n=v["n"], worst_mesh_mm=v["worst_mesh_mm"], control_move_mm=v["worst_control_move_mm"], control_turn_deg=v["worst_control_turn_deg"]) for g, v in t["groups"].items()},
                          keyed_past180_sweep_max_mm=max([x["sweep"]["mesh_mm_max_over_frames"] for x in rows if x.get("sweep")] or [0.0]))
    p = L(r + "pinned_rig_pinned.json")
    if p:
        rows = p["rows"]; o["pinned"] = {}
        for role in ("hand", "hips"):
            rr = [x for x in rows if x["role"] == role]
            o["pinned"][role] = dict(n=len(rr), pinned_moved_max_mm=max(x["pinned_joints_moved_mm_max"] for x in rr), rows_pinned_over_1mm=sum(1 for x in rr if x["pinned_joints_moved_mm_max"] > 1.0),
                                     miss_median_mm=p[role]["dragged_miss_mm_median"], miss_max_mm=p[role]["dragged_miss_mm_max"], rows_miss_over_5mm=sum(1 for x in rr if x["dragged_joint_miss_mm"] > 5.0),
                                     within_limits=p[role + "_within_puppet_limits"], beyond_limits=p[role + "_beyond_puppet_limits"])
        for g in sorted(set(x["group"] for x in rows)):
            gg = [x for x in rows if x["group"] == g]
            o["pinned"].setdefault("groups", {})[g] = dict(n=len(gg), pinned_moved_max_mm=max(x["pinned_joints_moved_mm_max"] for x in gg), miss_max_mm=max(x["dragged_joint_miss_mm"] for x in gg))
    m = L(r + "memory_rig_memory.json")
    if m: o["memory"] = dict(worst_rig_mm=m["worst_rig_mm"], worst_mesh_mm=m["worst_mesh_mm"], n_edits=m["n_edits"], used=m["edits_where_remembered_pose_was_still_used"])
    kp = L(r + "keep_rig_keep.json")
    if kp: o["keep"] = {n: {a: b for a, b in v.items() if a.startswith("frame")} for n, v in kp["cases"].items()}; o["keep_controls"] = {n: (v["controls_written"], v["controls_changed"]) for n, v in kp["cases"].items()}
    rd = L(r + "rigdrift_rig_rigdrift.json")
    if rd: o["rigdrift_mm"] = {n: v["drift_mm"] for n, v in rd["rows"].items()}
    dr = L(r + "drift_rig_drift.json")
    if dr: o["drift_final_mm"] = {n: v["final_mm"] for n, v in dr["rows"].items()}
    mg = L(r + "magnet_rig_magnet.json")
    h = L(r + "t4_foot_hold.json")
    if h:
        o["foot_hold"] = dict(fk_slip_mm=h["fk"]["slip"]["pos_mm_max"], fk_retimed_mm=h["fk"]["retime_B_to_30"]["pos_mm_max"], fk_puppet_keys_mm=h["fk"]["generated_keys"]["slip"]["pos_mm_max"], ik_found_mm=h["ik"]["found"]["slip"]["pos_mm_max"], ik_off_mm=h["ik"]["off"]["slip"]["pos_mm_max"])
    f = L(r + "t1_t2_fit_shift_mesh.json")
    if f:
        def fr(rows): return {"%s %.2f" % (x["pose"], x["size"]): dict(joint_max_mm=x["joints"]["dist_mm"]["max"], angle_max=max([a["angle"] for a in x["angles"]] or [0]), worst=(x["angles"][0]["joint"] if x["angles"] else None), mesh_max=x["mesh_skinned_puppet_vs_rig"]["max"], mesh_p95=x["mesh_skinned_puppet_vs_rig"]["p95"], lag_mesh_max=x["lag_during_drag"]["mesh_mm_max"], snap_mesh_max=x["snap_release_mesh_mm"]["max"]) for x in rows}
        o["fit_fk"] = fr(f["fk"]["rows"]); o["fit_ik_found"] = fr(f["ik"]["found"]["rows"]); o["fit_ik_off"] = fr(f["ik"]["off"]["rows"])
    S[k] = o

# v3 puppet run with the 4.1 rig_tests (same 4.1 starts), touch and pinned only
for m in ("T", "LIKOR", "LIKO"):
    o = {}
    tp = "results/rt_v3_%s_touch/touch_rig_touch.json" % m; pp_ = "results/rt_v3_%s_pinned/pinned_rig_pinned.json" % m
    t = L(tp)
    if t:
        rows = t["rows"]
        o["touch"] = dict(n_starts=t["n_starts"], worst_mesh_mm=t["worst_mesh_mm"], starts_over_1mm=sum(1 for x in rows if x["worst_mesh_mm"] > 1.0), worst_control_move_mm=t["worst_control_move_mm"], worst_control_turn_deg=t["worst_control_turn_deg"],
                          groups={g: dict(n=v["n"], worst_mesh_mm=v["worst_mesh_mm"], control_move_mm=v["worst_control_move_mm"], control_turn_deg=v["worst_control_turn_deg"]) for g, v in t["groups"].items()},
                          keyed_past180_sweep_max_mm=max([x["sweep"]["mesh_mm_max_over_frames"] for x in rows if x.get("sweep")] or [0.0]))
    p = L(pp_)
    if p:
        rows = p["rows"]; o["pinned"] = {}
        for role in ("hand", "hips"):
            rr = [x for x in rows if x["role"] == role]
            o["pinned"][role] = dict(n=len(rr), pinned_moved_max_mm=max(x["pinned_joints_moved_mm_max"] for x in rr), rows_pinned_over_1mm=sum(1 for x in rr if x["pinned_joints_moved_mm_max"] > 1.0),
                                     miss_median_mm=p[role]["dragged_miss_mm_median"], miss_max_mm=p[role]["dragged_miss_mm_max"], rows_miss_over_5mm=sum(1 for x in rr if x["dragged_joint_miss_mm"] > 5.0))
        for g in sorted(set(x["group"] for x in rows)):
            gg = [x for x in rows if x["group"] == g]
            o["pinned"].setdefault("groups", {})[g] = dict(n=len(gg), pinned_moved_max_mm=max(x["pinned_joints_moved_mm_max"] for x in gg), miss_max_mm=max(x["dragged_joint_miss_mm"] for x in gg))
    S["v3puppet_4.1starts_" + m] = o
json.dump(S, open("results/SUMMARY.json", "w"), indent=1)
print(json.dumps({k: {a: (b if a in ("check_problems", "memory", "foot_hold", "rigdrift_mm") else "...") for a, b in v.items()} for k, v in S.items()}, indent=1)[:6000])
