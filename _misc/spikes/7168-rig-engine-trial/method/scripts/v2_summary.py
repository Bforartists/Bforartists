"""Summarise results_v2/<id>.json (+ __run2, __run3). Plain Python."""
import json, os, glob, statistics
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results_v2")
ids = ["rigify__leg_single", "rigify__biped_light", "own__leg_single", "own__arm"]
out = {}
for i in ids:
    runs = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(R, i + "*.json")))]
    main = json.load(open(os.path.join(R, i + ".json")))
    row = {"sha": main["harness_sha256"][:16], "runs": len(runs)}
    a = main["A_size"]
    row["bones/deform/constraints/drivers"] = (a["bones"], a["deform_bones"], a["constraints_total"], a["drivers"]["total"])
    row["B"] = main["B_levels_summary"]
    row["D_verdicts"] = main["D_no_script"]["driver_tests"].get("verdicts")
    row["non_rest_pose"] = main["bones_with_non_rest_pose_in_file"]["count"]
    row["E"] = [v["same_session_vs_reloaded"] for v in main["E_F_roundtrip"]["variants"]]
    cost = {}
    for vi, v in enumerate(main["C_cost"]["variants"]):
        for mode in ("armature_only", "with_meshes", "with_meshes_armature_modifier_only"):
            for k in ("frame_step_config_keyed", "frame_step_all_bones_keyed", "full_reevaluation_step",
                      "full_reevaluation_step_file_pose", "drag_step"):
                vals = [r["C_cost"]["variants"][vi][mode][k]["median_ms"] for r in runs
                        if k in r["C_cost"]["variants"][vi][mode]]
                if vals:
                    cost["%s|%s|%s" % (v["name"], mode, k)] = (round(statistics.median(vals), 4), round(min(vals), 4), round(max(vals), 4))
        rat = [r["C_cost"]["variants"][vi]["armature_only"]["ratio_to_reference_200_bone_chain"] for r in runs]
        for k in rat[0]:
            vals = [x[k] for x in rat]
            cost["%s|ratio200|%s" % (v["name"], k)] = (round(statistics.median(vals), 3), min(vals), max(vals))
        cost["%s|locked" % v["name"]] = v["controls_locked_in_ui"]
        cost["%s|no_effect" % v["name"]] = v["controls_without_effect"]
    ref = [r["C_cost"]["reference_chain"] for r in runs]
    cost["ref200_frame"] = [x["mean_frame_step_ms"] for x in ref]
    cost["ref200_full"] = [x["mean_full_reevaluation_ms"] for x in ref]
    cost["ref_drift"] = [x["drift_between_before_and_after_percent"]["frame_step"] for x in ref]
    row["C"] = cost
    row["meshes"] = main["C_cost"]["meshes_used"]
    out[i] = row
json.dump(out, open(os.path.join(R, "summary_v2.json"), "w"), indent=1)
for i, row in out.items():
    print("=====", i)
    for k, v in row.items():
        if k == "C":
            for kk, vv in v.items():
                print("    ", kk, vv)
        else:
            print("  ", k, v)
