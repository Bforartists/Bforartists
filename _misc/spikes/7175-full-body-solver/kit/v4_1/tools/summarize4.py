"""Collects the numbers of PUPPET_REPORT_V4.md from the result files of this run (plain Python). Writes results/SUMMARY_V3_V4.json and prints a text table."""
import json, os, glob
V = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4_1/results")
J = lambda p: json.load(open(os.path.join(V, p)))
out = {}
CFG = [("v3", "v3"), ("v4", "v4"), ("v4L", "v4L")]


def touch(v):
    p = "%s_touch/touch_rig_touch.json" % v
    if not os.path.exists(os.path.join(V, p)): return None
    d = J(p); g = {}
    for r in d["rows"]:
        x = g.setdefault(r["group"], dict(n=0, mesh=0.0, rig=0.0, ctl_move=0.0, ctl_turn=0.0, pole_move=0.0, pole_turn=0.0, sweep_mesh=0.0, step_after=0.0, step_before=0.0))
        x["n"] += 1; x["mesh"] = max(x["mesh"], r["worst_mesh_mm"]); x["rig"] = max(x["rig"], r["worst_rig_mm"]); x["ctl_move"] = max(x["ctl_move"], r["worst_control_move_mm"]); x["ctl_turn"] = max(x["ctl_turn"], r["worst_control_turn_deg"])
        x["pole_move"] = max(x["pole_move"], r.get("worst_pole_move_mm", 0.0)); x["pole_turn"] = max(x["pole_turn"], r.get("worst_pole_turn_deg", 0.0))
        if r.get("sweep"):
            x["sweep_mesh"] = max(x["sweep_mesh"], r["sweep"]["mesh_mm_max_over_frames"]); x["step_after"] = max(x["step_after"], r["sweep"]["step_deg_after_max"]); x["step_before"] = max(x["step_before"], r["sweep"]["step_deg_before"])
    # the past-180 group split by kind, without the hips control (its 200 deg turn is beyond the puppet's limits, see report)
    sub = {}
    for r in d["rows"]:
        if r["group"] != "keyed_past180": continue
        kind = r["start"].split("|")[-1]; ctl = r["start"].split("|")[1]
        key = kind + ("_hips" if ctl == "spine_fk" else "")
        x = sub.setdefault(key, dict(n=0, sweep_mesh=0.0, step_after=0.0, step_before=0.0))
        x["n"] += 1; x["sweep_mesh"] = max(x["sweep_mesh"], r["sweep"]["mesh_mm_max_over_frames"]); x["step_after"] = max(x["step_after"], r["sweep"]["step_deg_after_max"]); x["step_before"] = max(x["step_before"], r["sweep"]["step_deg_before"])
    ctl = {}
    for r in d["rows"]:
        if r["group"] != "keyed_past180": continue
        ctl.setdefault(r["start"].split("|")[1] + "|" + r["start"].split("|")[-1], 0.0)
        ctl[r["start"].split("|")[1] + "|" + r["start"].split("|")[-1]] = max(ctl[r["start"].split("|")[1] + "|" + r["start"].split("|")[-1]], r["sweep"]["mesh_mm_max_over_frames"])
    return dict(n_starts=d["n_starts"], worst_mesh=d["worst_mesh_mm"], groups=g, past180_by_kind=sub, past180_by_control=ctl,
                rows_over_0p05=sorted([(r["start"], round(r["worst_mesh_mm"], 3)) for r in d["rows"] if r["worst_mesh_mm"] > 0.05], key=lambda t: -t[1]),
                starts_over_1mm=sum(1 for r in d["rows"] if r["worst_mesh_mm"] > 1.0))


def pinned(v):
    p = "%s_pinned/pinned_rig_pinned.json" % v
    if not os.path.exists(os.path.join(V, p)): return None
    d = J(p); o = {}
    for role in ("hand", "hips"):
        o[role] = {k: d[role][k] for k in ("n", "pinned_first_joint_moved_mm_max", "dragged_miss_mm_max", "dragged_miss_mm_median")}
    g = {}
    for r in d["rows"]:
        x = g.setdefault(r["group"], dict(pinned=0.0, miss=0.0)); x["pinned"] = max(x["pinned"], r["pinned_first_joint_moved_mm_max"]); x["miss"] = max(x["miss"], r["dragged_joint_miss_mm"])
    o["by_group"] = g; o["rows"] = {r["start"] + "|" + r["role"]: (r["pinned_first_joint_moved_mm_max"], r["dragged_joint_miss_mm"]) for r in d["rows"]}
    return o


def fit(v, pre=None):
    pre = pre or v
    p = "%s_fit/t1_t2_fit_shift_mesh.json" % pre
    if not os.path.exists(os.path.join(V, p)): return None
    d = J(p); rows = d["fk"]["rows"]
    o = dict(fk_joint_mm_max=max(r["joints"]["dist_mm"]["max"] for r in rows), fk_angle_deg_max=max(r["joints"]["angle_deg"]["max"] for r in rows),
             fk_worst_angle=max(((r["joints"]["worst_angle"][0][1], r["joints"]["worst_angle"][0][0], r["pose"], r["size"]) for r in rows if r["joints"]["worst_angle"]), default=None),
             fk_mesh_max=max(r["mesh_skinned_puppet_vs_rig"]["max"] for r in rows), fk_mesh_p95_max=max(r["mesh_skinned_puppet_vs_rig"]["p95"] for r in rows),
             fk_control_residual_deg_max=max(r["control_residual_max"]["deg"] for r in rows), n_rows=len(rows))
    for k in ("found", "off"):
        rr = d["ik"][k]["rows"]; o["ik_" + k + "_joint_mm_max"] = max(r["joints"]["dist_mm"]["max"] for r in rr)
    return o


def hold(v):
    p = "%s_hold/t4_foot_hold.json" % v
    if not os.path.exists(os.path.join(V, p)): return None
    d = J(p)
    return dict(fk_slip_mm=d["fk"]["slip"]["pos_mm_max"], fk_slip_rot_deg=d["fk"]["slip"]["rot_deg_max"], fk_retime_mm=d["fk"]["retime_B_to_30"]["pos_mm_max"],
                fk_generated_slip_mm=d["fk"]["generated_keys"]["slip"]["pos_mm_max"], ik_found_slip_mm=d["ik"]["found"]["slip"]["pos_mm_max"], ik_off_slip_mm=d["ik"]["off"]["slip"]["pos_mm_max"])


def roundtrip(v):
    p = "%s_roundtrip/t3_roundtrip.json" % v
    if not os.path.exists(os.path.join(V, p)): return None
    d = J(p); o = {}
    for k in ("fk", "ik_stretch_found", "ik_stretch_off"):
        rows = d[k]["rows"]; o[k] = {kk: max(r.get(kk, 0) or 0 for r in rows) for kk in rows[0] if isinstance(rows[0][kk], (int, float)) and "mm" in kk}
    return o


def check(v):
    p = "%s_check/check_map.json" % v
    if not os.path.exists(os.path.join(V, p)): return None
    d = J(p)
    return dict(problems=d["problems"], fit_fk=[(r["pose"], r["joint_max_mm"], r["angle_max"]) for r in d["fit_fk"]], rest=d["rest_vs_deform_mm"], notes=d["notes"][:3])


def keep(v):
    p = "%s_keep/keep_rig_keep.json" % v
    if not os.path.exists(os.path.join(V, p)): return None
    return {k: x for k, x in J(p)["cases"].items()}


def flip(v):
    p = "flip_%s/flip.json" % v
    return J(p) if os.path.exists(os.path.join(V, p)) else None


def gain(v):
    p = "gain_%s/gain.json" % v
    return J(p) if os.path.exists(os.path.join(V, p)) else None


for name, fn in (("touch", touch), ("pinned", pinned), ("fit", fit), ("hold", hold), ("roundtrip", roundtrip), ("check", check), ("keep", keep)):
    out[name] = {v: fn(v) for v in ("v3", "v4", "v4L")}
out["fit"]["v4readorg"] = fit("v4readorg"); out["check"]["v4readorg"] = check("v4readorg")
out["flip"] = {v: flip(v) for v in ("v3", "v4", "v4stale")}
out["gain"] = {v: gain(v) for v in ("v3", "v4")}
json.dump(out, open(os.path.join(V, "SUMMARY_V3_V4.json"), "w"), indent=1, default=str)
print(json.dumps(out, indent=1, default=str)[:200000])
