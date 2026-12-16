"""Reads results/*.json and prints one table of pass / fail lines (the summary table of FINDINGS.md), writes results/summary.json,
exits 1 when a line fails. Run by run_all.sh with the system Python:  python tests/summarize.py
The thresholds are the ones of the brief: rest displacement 1e-5 m (float noise is 5e-7), plain Blender match 1e-5 m."""
import json, os, sys
R = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")


def load(n):
    with open(os.path.join(R, n)) as f:
        return json.load(f)


rows = []


def add(test, what, ok, number):
    rows.append(dict(test=test, what=what, ok=bool(ok), number=number))


t4 = load("t4_options.json")
t6 = load("t6_remove.json")
tm = load("t_meshes.json")
rest = max([r["rest_disp_max_m"] for r in t4["rows"]] + [r["rest_disp_max_m"] for r in tm] + [v["rest_disp_after_m"] for v in t6.values()])
add("T1", "rest: mesh stays where it was (160 option runs, 8 mesh runs, 6 remove runs)", rest < 1e-5, "max %.1e m" % rest)
t2 = load("t2_bend.json")
gap = max(c["pos_gap_m"] for r in t2 for c in r["continuity"]) if any(r["continuity"] for r in t2) else 0.0
bad = [r["label"] for r in t2 if r["bendy_max_near_borders_deg"] is not None and r["bendy_max_near_borders_deg"] > r["plain_max_angle_deg"] + 1e-6]
add("T2", "bend: no kink at unit borders (section angle at borders <= plain chain; control position gap)", not bad and gap < 1e-5, "gap max %.1e m; %d of %d cases above plain at borders%s" % (gap, len(bad), len(t2), (": " + ", ".join(bad)) if bad else ""))
t3 = load("t3_stretch.json")
ok3 = all((r["tip_to_control_head_m"] < 1e-4) if r["cfg"].get("stretch", True) else (abs(r["tip_to_control_head_m"] - r["control_moved_m"]) < 1e-4) for r in t3)
add("T3", "stretch: tip follows the pulled control (off: it does not)", ok3, "on %.1e m, off %.3f m" % (max(r["tip_to_control_head_m"] for r in t3 if r["cfg"].get("stretch", True)), max(r["tip_to_control_head_m"] for r in t3 if not r["cfg"].get("stretch", True))))
add("T4", "options: every combination runs, counts as documented", t4["fails"] == 0 or t4["fails"] == [], "%s runs, %s fails" % (t4["total"], t4["fails"] if not isinstance(t4["fails"], list) else len(t4["fails"])))
t5 = load("t5_undo.json")
nd = {k: (v["n_differences"] if "n_differences" in v else None) for k, v in t5.items()}
add("T5", "undo / redo: one step restores everything (full dump)", all(v == 0 for v in nd.values() if v is not None), "%d scenarios, differences after undo: %s" % (len([v for v in nd.values() if v is not None]), "none" if all(v == 0 for v in nd.values() if v is not None) else sorted(set(v for v in nd.values() if v is not None))))
add("T6", "remove: plain chain back, rest unchanged, nothing left over", all(v["rest_disp_after_m"] < 1e-5 and v["all_groups_are_bones"] for v in t6.values()), "rest max %.1e m" % max(v["rest_disp_after_m"] for v in t6.values()))
p7 = [load("t7_plain_%s.json" % n) for n in ("s12", "arms", "branch")]
add("T7", "plain Blender reads a converted file, add-on absent", all(p["max_abs_diff_m"] < 1e-5 and not p["operator_present"] and p["same_count"] for p in p7), "max diff %.1e m on %d files" % (max(p["max_abs_diff_m"] for p in p7), len(p7)))
add("T8", "register / unregister twice, nothing left", load("t8_register.json")["clean"], "clean")
tk = load("t_keys.json")
rk = [r for r in tk if "rig" in r]
add("Keys", "Per Bone moves the F-curves: nothing left on old names, old joints stay on a bone head, mesh at keyed frames",
    all(r["fcurves_left_on_old_names"] == 0 and r["old_joint_to_new_bone_head_max_mm"] < 0.1 for r in rk),
    "%d runs; joints max %.4f mm; mesh after vs before max %.1f mm (keys not moved: up to %.0f mm)" % (len(rk), max(r["old_joint_to_new_bone_head_max_mm"] for r in rk),
                                                                                                    max(r["mesh_after_vs_before_max_mm"] for r in rk), max(r["keys_not_moved_max_mm"] for r in rk)))
mg = [r for r in tk if "merged_units" in r][0]["merged_units"]
add("Keys", "merged units warn and name the bones", all(any("NOT moved" in m for _k, m in r["messages"]) for r in mg if r["config"] != "Units: Per Bone") and any("moved to their new controls" in m for _k, m in mg[-1]["messages"]), "Units One / Number 3 warn, Per Bone reports the move")
pc = load("t_pose_convert.json")
add("Pose", "Convert in Pose Mode uses the pose selection; pose mirror; refuses without selection", pc["all_ok"], "4 cases")
rr = load("t_remove_rule.json")
add("Remove", "unit goes when its bendy bone or both its controls are selected; one control removes nothing", rr[-1]["all_ok"], "%d cases, Edit and Pose Mode" % (len(rr) - 1))
eg = load("t_edit_grow.json")
add("Edit", "sidebar rows + Copy to Selected (one undo step), Grow from bone / control", eg.get("all_ok", False), "Edit and Pose Mode")
tf = load("t_follow.json")


def pick(rig, cfg, fit, k):
    return [r for r in tf if r["rig"] == rig and r["config"] == cfg and r["follow_chain_curve"] == fit][0][k]


add("Curve", "Follow Chain Curve: s12 2 units drawn curve to the old chain (mean mm, off to on)", pick("s12", "2 units", True, "rest_curve_to_old_bones_mean_mm") < pick("s12", "2 units", False, "rest_curve_to_old_bones_mean_mm") / 3,
    "%.1f to %.1f mm; max %.1f to %.1f" % (pick("s12", "2 units", False, "rest_curve_to_old_bones_mean_mm"), pick("s12", "2 units", True, "rest_curve_to_old_bones_mean_mm"),
                                           pick("s12", "2 units", False, "rest_curve_to_old_bones_max_mm"), pick("s12", "2 units", True, "rest_curve_to_old_bones_max_mm")))
same = all(abs(pick("straight6", c, True, "bent_vs_plain_mean_mm") - pick("straight6", c, False, "bent_vs_plain_mean_mm")) < 1e-6 for c in ("1 unit", "3 units", "per bone"))
add("Curve", "a straight chain is not changed by the fit", same, "identical bent results on 3 configs")
w = [(r["rig"], r["config"]) for r in tf if r["follow_chain_curve"] and r["rest_curve_to_old_bones_mean_mm"] > [q for q in tf if q["rig"] == r["rig"] and q["config"] == r["config"] and not q["follow_chain_curve"]][0]["rest_curve_to_old_bones_mean_mm"] + 0.5]
add("Curve", "the fit never makes the drawn curve worse (mean to old chain, tolerance 0.5 mm)", not w, "worse in: %s" % (w if w else "none"))
width = max(len(r["what"]) for r in rows)
print("| Test | Result | What | Number |\n|---|---|---|---|")
for r in rows:
    print("| %s | %s | %s | %s |" % (r["test"], "pass" if r["ok"] else "FAIL", r["what"], r["number"]))
with open(os.path.join(R, "summary.json"), "w") as f:
    json.dump(rows, f, indent=1)
sys.exit(0 if all(r["ok"] for r in rows) else 1)
