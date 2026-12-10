"""Plain python. Reads the result files of the extra runs and prints the numbers used in ENGINE_PUPPET_V4_1.md; writes results/TABLE_NUMBERS.json."""
import json, glob, os
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def L(p):
    try: return json.load(open(W + "/" + p))
    except Exception: return None
R = lambda x: round(x, 3) if isinstance(x, float) else x
T = {}
F = "cases_rest_loc_bodyturn_scale_knee_feet_pitch.json"
runs = ["v3_spine1", "v41_spine1", "v41_spine1_live", "v3_tester", "v41_tester"]
T["cases"] = {}
for r in runs:
    d = L("results/cases_%s/%s" % (r, F))
    if d: T["cases"][r] = {g: {k: R(v) for k, v in s.items()} for g, s in d["summary"].items()}
T["bodyturn_rows"] = {}
for r in runs:
    d = L("results/cases_%s/%s" % (r, F))
    if d: T["bodyturn_rows"][r] = [dict(start=x["start"], touch_mesh=R(x["touch"]["worst"]["mesh"]), body_ctl_move_mm=R(x["touch"]["worst"]["ctl_loc"]), body_ctl_turn_deg=R(x["touch"]["worst"]["ctl_rot"]), hand_miss=R(x["drags"]["hand"]["miss_mm"]), hips_miss=R(x["drags"]["hips"]["miss_mm"])) for x in d["rows"] if x["group"] == "bodyturn"]
T["loc_rows"] = {}
for r in runs:
    d = L("results/cases_%s/%s" % (r, F))
    if d: T["loc_rows"][r] = sorted([dict(start=x["start"], touch_mesh=R(x["touch"]["worst"]["mesh"]), hand_miss=R(x["drags"]["hand"]["miss_mm"])) for x in d["rows"] if x["group"] == "loc"], key=lambda z: -z["touch_mesh"])[:5]
# timing from the cases (rest start)
T["step_ms_rest"] = {}
for r in runs:
    d = L("results/cases_%s/%s" % (r, F))
    if d:
        x = [y for y in d["rows"] if y["group"] == "rest"][0]; T["step_ms_rest"][r] = {ro: dict(solve=R(x["drags"][ro]["solve_ms_median"]), write=R(x["drags"][ro]["write_ms_median"]), step=R(x["drags"][ro]["step_ms_median"])) for ro in x["drags"]}
# keys.py
T["keys"] = {}
for v in ("v3", "v41"):
    d = L("results/keys_%s_spine1/keys.json" % v)
    if d: T["keys"][v] = {k: dict(other_frames_mesh=R(x["other_frames_mesh_max"]), legs=R(x["other_frames_legs_max"]), watch_turn_deg=R(x["watch_other_frames_turn_max_deg"]), miss=R(x["drag_miss_mm"]), pins=R(x["drag_pins_mm"])) for k, x in d.items() if k != "info"}
# touchkeys, dragkeys, repeat
T["touchkeys"] = {}
for v in ("v3", "v41"):
    d = L("results/rt_%s_touchkeys_s1/touchkeys_touchkeys.json" % v)
    if not d: continue
    o = {}
    for k in ("euler", "quat", "axis"):
        for it in ("BEZIER", "LINEAR", "CONSTANT"):
            rr = [x for x in d["rows"] if x["kind"] == k and x["interp"] == it]
            o["%s|%s" % (k, it)] = dict(at_key_mesh=R(max(x["mesh_mm_max_over_frames"] for x in rr if x["at_key"])), between_mesh=R(max(x["mesh_mm_max_over_frames"] for x in rr if not x["at_key"])),
                                        channel_change=R(max(x["channel_change_max"] for x in rr)), curves_new=max(x["new_curves_max"] for x in rr), keys_added=max(x["keys_added_max"] for x in rr), key_value_changed=R(max(x["existing_key_change_max"] for x in rr)))
    o["_all"] = dict(worst_mesh=R(d["worst_mesh_mm"]), rows_over_1mm=d["rows_over_1mm"], n_rows=d["n_rows"], worst_channel=R(d["worst_channel_change"]))
    T["touchkeys"][v] = o
T["dragkeys"] = {}
for v in ("v3", "v41"):
    d = L("results/rt_%s_dragkeys_s1/dragkeys_dragkeys.json" % v)
    if d: T["dragkeys"][v] = {k: dict(step_before=R(max(x["step_deg_before"] for x in d["rows"] if x["kind"] == k)), step_after=R(max(x["step_deg_after"] for x in d["rows"] if x["kind"] == k)), outside_mm=R(max(x["mesh_outside_neighbour_keys_mm"] for x in d["rows"] if x["kind"] == k))) for k in ("euler", "quat", "axis")}
T["repeat"] = {}
for v in ("v3", "v41"):
    d = L("results/rt_%s_repeat_s1/repeat_repeat.json" % v)
    if d: T["repeat"][v] = {"%s|%s" % (r["kind"], r["interp"]): {n: dict(mesh=R(a["mesh_mm_max_over_frames"]), keys_added=a["keys_added"], key_changed=R(a["existing_key_change_max"])) for n, a in r["after"].items()} for r in d["rows"]}
# keyed_past180 in the touch test
T["keyed180"] = {}
for tag, p in (("v3code_spine1", "results/rt_v3p_touch_s1/touch_rig_touch.json"), ("v41_spine1", "kits/v4_1_spine1/results/touch_rig_touch.json"), ("v3code_tester", "results/rt_v3p_touch_t/touch_rig_touch.json"), ("v41_tester", "kits/v4_1_tester/results/touch_rig_touch.json")):
    d = L(p)
    if not d: continue
    sw = [r for r in d["rows"] if r["group"] == "keyed_past180" and r.get("sweep")]
    T["keyed180"][tag] = dict(n=len(sw), mesh_over_frames_max=R(max(r["sweep"]["mesh_mm_max_over_frames"] for r in sw)), rows_over_1mm=sum(r["sweep"]["mesh_mm_max_over_frames"] > 1 for r in sw), at_touch_frame_max=R(max(r["sweep"]["mesh_at_touch_frame_max"] for r in sw)),
                              step_before=R(max(r["sweep"]["step_deg_before"] for r in sw)), step_after=R(max(r["sweep"]["step_deg_after_max"] for r in sw)), body_control_rows_over_1mm=[r["start"] for r in sw if r["sweep"]["mesh_mm_max_over_frames"] > 1][:6],
                              touch_control_move_max=R(max(r["worst_control_move_mm"] for r in sw)), touch_control_turn_max=R(max(r["worst_control_turn_deg"] for r in sw)))
    T.setdefault("touch_groups", {})[tag] = {g: dict(n=s["n"], mesh=R(s["worst_mesh_mm"]), move=R(s["worst_control_move_mm"]), turn=R(s["worst_control_turn_deg"])) for g, s in d["groups"].items()}
    T.setdefault("touch_total", {})[tag] = dict(n=d["n_starts"], mesh=R(d["worst_mesh_mm"]), rig=R(d["worst_rig_mm"]), move=R(d["worst_control_move_mm"]), turn=R(d["worst_control_turn_deg"]), over_1mm=sum(r["worst_mesh_mm"] > 1 for r in d["rows"]))
# pinned by group
T["pinned_groups"] = {}
for tag, p in (("v3code_spine1", "results/rt_v3p_pinned_s1/pinned_rig_pinned.json"), ("v41_spine1", "kits/v4_1_spine1/results/pinned_rig_pinned.json"), ("v3code_tester", "results/rt_v3p_pinned_t/pinned_rig_pinned.json"), ("v41_tester", "kits/v4_1_tester/results/pinned_rig_pinned.json"),
               ("v3code_scalelen", "results/rt_v3p_pinned_scalelen/pinned_rig_pinned.json"), ("v41_scalelen_live0", "results/rt_v41_pinned_scalelen_off/pinned_rig_pinned.json"), ("v41_scalelen_live1", "results/rt_v41_pinned_scalelen_on/pinned_rig_pinned.json"),
               ("v41_unwr_live0", "results/rt_v41_pinned_unwr_live0/pinned_rig_pinned.json"), ("v41_unwr_live1", "results/rt_v41_pinned_unwr_live1/pinned_rig_pinned.json")):
    d = L(p)
    if not d: continue
    g = {}
    for r in d["rows"]:
        x = g.setdefault("%s|%s" % (r["group"], r["role"]), [0.0, 0.0, 0]); x[0] = max(x[0], r["pinned_first_joint_moved_mm_max"]); x[1] = max(x[1], r["dragged_joint_miss_mm"]); x[2] += 1
    T["pinned_groups"][tag] = {k: dict(n=v[2], pins_mm=R(v[0]), miss_mm=R(v[1])) for k, v in g.items()}
for tag, p in (("v3code_scalelen", "results/rt_v3p_touch_scalelen/touch_rig_touch.json"), ("v41_scalelen_live0", "results/rt_v41_touch_scalelen_off/touch_rig_touch.json"), ("v41_scalelen_live1", "results/rt_v41_touch_scalelen_on/touch_rig_touch.json"),
               ("v41_unwr_live0", "results/rt_v41_touch_unwr_live0/touch_rig_touch.json"), ("v41_unwr_live1", "results/rt_v41_touch_unwr_live1/touch_rig_touch.json")):
    d = L(p)
    if d: T.setdefault("touch_groups", {})[tag] = {g: dict(n=s["n"], mesh=R(s["worst_mesh_mm"]), move=R(s["worst_control_move_mm"])) for g, s in d["groups"].items()}
# body spin diagnosis
d = L("results/diag_bodyspin_v41/diag_bodyspin.json")
if d: T["bodyspin_diag"] = {k: dict(curve_len=R(v["curve_length_at_11"]), other_mesh=R(v["other_frames_mesh_max"]), legs=R(v["other_frames_legs_max"])) for k, v in d.items() if k != "info"}
json.dump(T, open(W + "/results/TABLE_NUMBERS.json", "w"), indent=1)
print(json.dumps(T, indent=1))
