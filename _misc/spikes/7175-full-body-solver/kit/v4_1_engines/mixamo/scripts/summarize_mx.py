"""Reads result files of this folder and writes results/SUMMARY.json (plain numbers, each with the file it came from). Prints a short text."""
import json, os, glob, statistics as st
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4_1_engines/mixamo"); RS = W + "/results"
def J(p):
    p = RS + "/" + p
    return json.load(open(p)) if os.path.exists(p) else None
S = {}
def touch_sum(d):
    rows = d["rows"]
    return dict(n_starts=d["n_starts"], worst_mesh_mm=d["worst_mesh_mm"], worst_rig_mm=d["worst_rig_mm"], worst_control_move_mm=d["worst_control_move_mm"], worst_control_turn_deg=d["worst_control_turn_deg"],
                starts_mesh_over_1mm=sum(1 for r in rows if r["worst_mesh_mm"] > 1.0), starts_control_move_over_1mm=sum(1 for r in rows if r["worst_control_move_mm"] > 1.0),
                starts_control_turn_over_1deg=sum(1 for r in rows if r["worst_control_turn_deg"] > 1.0), worst_pole_move_mm=max(r["worst_pole_move_mm"] for r in rows), worst_pole_turn_deg=max(r["worst_pole_turn_deg"] for r in rows),
                groups={g: dict(n=x["n"], mesh=x["worst_mesh_mm"], rig=x["worst_rig_mm"], ctl_move=x["worst_control_move_mm"], ctl_turn=x["worst_control_turn_deg"], pole_move=max(r["worst_pole_move_mm"] for r in rows if r["group"] == g), pole_turn=max(r["worst_pole_turn_deg"] for r in rows if r["group"] == g)) for g, x in d["groups"].items()})
def touch_cmp(a, b):
    ra = {r["start"]: r for r in a["rows"]}; rb = {r["start"]: r for r in b["rows"]}; worse = []
    for k in ra:
        if k in rb and rb[k]["worst_mesh_mm"] > ra[k]["worst_mesh_mm"] + 0.05: worse.append((k, ra[k]["worst_mesh_mm"], rb[k]["worst_mesh_mm"]))
    return dict(common=len(set(ra) & set(rb)), only_v3=len(set(ra) - set(rb)), only_v41=len(set(rb) - set(ra)), worse_mesh_over_0p05=worse)
for mp in ("best", "tester"):
    a = J("touch_v3_%s/touch_rig_touch.json" % mp)
    b = J("kit_v41_best/results/touch_rig_touch.json".replace("kit_v41_best/results", "../kit_v41_best/results")) if mp == "best" else J("touch_v41_tester/touch_rig_touch.json")
    if a and b: S["touch_" + mp] = dict(v3=touch_sum(a), v41=touch_sum(b), cmp=touch_cmp(a, b))
def pin_sum(d):
    o = {}
    for role in ("hand", "hips"):
        r = [x for x in d["rows"] if x["role"] == role]
        for nm, sel in (("all", r), ("within", [x for x in r if x["limit_clamp_deg"] <= 2.0]), ("beyond", [x for x in r if x["limit_clamp_deg"] > 2.0])):
            o["%s_%s" % (role, nm)] = dict(n=len(sel), pinned_first_max=max([x["pinned_first_joint_moved_mm_max"] for x in sel] or [0]), pinned_all_max=max([x["pinned_joints_moved_mm_max"] for x in sel] or [0]),
                                           orient_max_deg=max([x["pinned_orient_change_deg_max"] for x in sel] or [0]), miss_max=max([x["dragged_joint_miss_mm"] for x in sel] or [0]), miss_median=st.median([x["dragged_joint_miss_mm"] for x in sel] or [0]),
                                           n_pinned_over_1mm=sum(1 for x in sel if x["pinned_first_joint_moved_mm_max"] > 1.0), n_miss_over_5mm=sum(1 for x in sel if x["dragged_joint_miss_mm"] > 5.0))
    return o
def pin_cmp(a, b):
    ra = {(r["start"], r["role"]): r for r in a["rows"]}; rb = {(r["start"], r["role"]): r for r in b["rows"]}; worse = []; better = 0
    for k in ra:
        if k not in rb: continue
        x, y = ra[k], rb[k]
        if y["pinned_first_joint_moved_mm_max"] > x["pinned_first_joint_moved_mm_max"] + 0.05 or y["dragged_joint_miss_mm"] > x["dragged_joint_miss_mm"] + 0.05:
            worse.append((k, round(x["pinned_first_joint_moved_mm_max"], 2), round(y["pinned_first_joint_moved_mm_max"], 2), round(x["dragged_joint_miss_mm"], 2), round(y["dragged_joint_miss_mm"], 2)))
        elif x["pinned_first_joint_moved_mm_max"] > y["pinned_first_joint_moved_mm_max"] + 0.05 or x["dragged_joint_miss_mm"] > y["dragged_joint_miss_mm"] + 0.05: better += 1
    return dict(common=len(set(ra) & set(rb)), better=better, worse=worse)
for mp in ("best", "tester"):
    a = J("pinned_v3_%s/pinned_rig_pinned.json" % mp)
    b = J("../kit_v41_best/results/pinned_rig_pinned.json") if mp == "best" else J("pinned_v41_tester/pinned_rig_pinned.json")
    if a and b: S["pinned_" + mp] = dict(v3=pin_sum(a), v41=pin_sum(b), cmp=pin_cmp(a, b))
json.dump(S, open(RS + "/SUMMARY.json", "w"), indent=1)
for k, v in S.items(): print(k, json.dumps({kk: (vv if kk != "cmp" else {a: (b if not isinstance(b, list) else len(b)) for a, b in vv.items()}) for kk, vv in v.items()})[:1500]); print()
