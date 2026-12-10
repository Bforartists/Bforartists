import json, glob, numpy as np
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5/results/")
def J(pat):
    fs = glob.glob(W + pat); return json.load(open(fs[0])) if fs else None
out = {}
# (c) small drags, Rigify
sd = {}
for v in ("v3", "v4_1", "v5"):
    rows = J("%s_rig_smalldrag/*.json" % v)["rows"]
    def agg(size):
        r = [x for x in rows if (abs(x["size_mm"] - size) < 1e-6 if size is not None else x["size_mm"] > 50)]
        return dict(controls_changed_median=float(np.median([x["controls_changed"] for x in r])), controls_changed_max=max(x["controls_changed"] for x in r), keys_median=float(np.median([x["keys_added"] for x in r])), keys_max=max(x["keys_added"] for x in r),
                    mesh_move_median=float(np.median([x["mesh_move_mm"] for x in r])), n=len(r))
    sd[v] = {"touch_0mm": agg(0.0), "0.001mm": agg(0.001), "0.1mm": agg(0.1), "1mm": agg(1.0), "normal(>50mm)": agg(None)}
out["smalldrag_rigify"] = sd
for tag, pats in (("mixamo", ["mx_v4_1_smalldrag", "mx_v5_smalldrag"]), ("rigcreator", ["rcA_v5_smalldrag"])):
    out["smalldrag_" + tag] = {}
    for pat in pats:
        d = J(pat + "/*.json")
        if not d: continue
        rows = d["rows"]
        out["smalldrag_" + tag][pat] = {str(s): dict(controls_changed_median=float(np.median([x["controls_changed"] for x in rows if abs(x["size_mm"] - s) < 1e-6])), keys_median=float(np.median([x["keys_added"] for x in rows if abs(x["size_mm"] - s) < 1e-6]))) for s in (0.0, 0.001, 0.1, 1.0)}
# (d) newcurve
out["newcurve"] = {v: J("%s_rig_newcurve/*.json" % v)["rows"] for v in ("v3", "v4_1", "v5")}
# (b) quatkeys
qk = {}
for v, pat in (("v3", "v3_rig_quatkeys"), ("v4_1", "v4_1_rig_quatkeys"), ("v5", "v5_rig_quatkeys"), ("rc_v3", "rc_v3_q"), ("rc_v4_1", "rc_v4_1_q"), ("rc_v5", "rc_v5_q"), ("rcbody_v3", "rcbody_v3_q"), ("rcbody_v4_1", "rcbody_v4_1_q"), ("rcbody_v5", "rcbody_v5_q")):
    d = J(pat + "/*.json")
    if not d: continue
    rows = d["rows"]; qk[v] = dict(worst_mm=d["worst_tool_vs_hand_mm"], rows_over_1mm=d["rows_over_1mm"], n=d["n_rows"], control=rows[0]["control"],
                                   by_D_frame11={str(int(r["D"])): dict(curve_len=round(r["curve_len_before"], 3), tool_key_len=round(r["tool_key_length"], 3), vs_hand_mm=round(r["tool_vs_hand_key_mm"], 3)) for r in rows if r["frame"] == 11},
                                   changed_by_drag_all=all(r["control_changed_by_drag"] for r in rows))
out["quatkeys"] = qk
# (e) touchkeys over rigs and versions
tk = {}
for rig in ("rigify", "rigcreator", "mixamo", "arp", "cloudrig"):
    for v in ("v3", "v4_1", "v5"):
        pat = ("%s_rig_touchkeys" % v) if rig == "rigify" else ("%s_%s_touchkeys" % (rig, v))
        d = J(pat + "/*.json")
        if d: tk["%s|%s" % (rig, v)] = dict(worst_mesh_mm=d["worst_mesh_mm"], worst_channel_change=d["worst_channel_change"], rows_over_1mm=d["rows_over_1mm"], n_rows=d["n_rows"], quat_key_w=[r["key_check"] for r in d["rows"] if r.get("key_check")][:1])
    tk["%s|v4_1 own test (frozen 4.1 rig_tests.py)" % rig] = "crashed (exit 1)" if rig != "rigify" else "ran"
out["touchkeys"] = tk
# pinned/touch rigify
for t in ("touch",):
    out["touch_rigify"] = {v: dict(worst_mesh_mm=J("%s_rig_touch/*.json" % v)["worst_mesh_mm"], worst_rig_mm=J("%s_rig_touch/*.json" % v)["worst_rig_mm"], worst_control_turn_deg=J("%s_rig_touch/*.json" % v)["worst_control_turn_deg"]) for v in ("v3", "v4_1", "v5")}
pn = {}
for v in ("v3", "v4_1", "v5"):
    d = J("%s_rig_pinned/*.json" % v); rows = d["rows"]
    pn[v] = dict(rows=len(rows), worst_miss=max(r["dragged_joint_miss_mm"] for r in rows), median_miss=float(np.median([r["dragged_joint_miss_mm"] for r in rows])), worst_pinned_move=max(r["pinned_joints_moved_mm_max"] for r in rows), median_pinned_move=float(np.median([r["pinned_joints_moved_mm_max"] for r in rows])))
a = J("v4_1_rig_pinned/*.json")["rows"]; b = J("v5_rig_pinned/*.json")["rows"]
dm = [(y["dragged_joint_miss_mm"] - x["dragged_joint_miss_mm"], x["start"]) for x, y in zip(a, b)]; dp = [(y["pinned_joints_moved_mm_max"] - x["pinned_joints_moved_mm_max"], x["start"]) for x, y in zip(a, b)]
pn["v5_minus_v4_1"] = dict(miss_increase_max=max(dm), miss_decrease_max=min(dm), rows_miss_worse_over_005mm=sum(1 for x, _ in dm if x > 0.05), pin_increase_max=max(dp), rows_pin_worse_over_005mm=sum(1 for x, _ in dp if x > 0.05), rows=len(a))
out["pinned_rigify"] = pn
# dragkeys, repeat
out["dragkeys"] = {v: dict(worst_step_growth_deg=J("%s_rig_dragkeys/*.json" % v)["worst_step_growth_deg"], worst_outside_mm=J("%s_rig_dragkeys/*.json" % v)["worst_outside_mm"]) for v in ("v3", "v4_1", "v5")}
out["repeat"] = {v: [(r["kind"], r["interp"], r["after"]["50"]["mesh_mm_max_over_frames"] if "50" in r["after"] else r["after"][50]["mesh_mm_max_over_frames"]) for r in J("%s_rig_repeat/*.json" % v)["rows"]] for v in ("v3", "v4_1", "v5")}
# check
chk = {}
for tag in ("cloudT_v4_1", "cloudT_v5", "cloudLIKOR_v4_1", "cloudLIKOR_v5", "rigify_v5s1", "finalT", "finalLIKOR", "finalrigify"):
    d = J("%s_check/*.json" % tag)
    if d: chk[tag] = dict(problems=len(d["problems"]), warnings=d.get("warnings"), overridden_in_stored_state=d.get("overridden_in_stored_state"), n_states=len(d.get("switch_states", [])), states_with_overrides=[s["state"] for s in d.get("switch_states", []) if s["overridden_controls"]],
                          notes_shared=[n for n in d["notes"] if "one control for several joints" in n][:4], problems_list=d["problems"][:8])
out["check"] = chk
fr = {}
for f in ("v3_A", "v4_1_A", "v4_1_B", "v5_C"):
    d = json.load(open(W + "f_root/%s.json" % f)); fr[f] = d["rows"]
out["f_root"] = fr
json.dump(out, open(W + "SUMMARY_STAGE1.json", "w"), indent=1)
print(json.dumps({k: out[k] for k in ("smalldrag_rigify", "newcurve", "quatkeys", "touchkeys", "touch_rigify", "pinned_rigify", "dragkeys", "repeat")}, indent=0)[:9000])
